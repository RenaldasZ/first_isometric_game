import json
import unittest
from typing import get_args

from litestar.testing import TestClient

from client.core.state import GameState
from server.app import create_app
from server.game import Game
from server.storage import Storage
from server.world import SPAWN_ROWS, World
from shared.forest import BRIDGE, CLEARING, FOREST_TREES, HERACLES_TILE
from shared.pathfinding import find_path
from shared.places import FOREST, ISLAND, PLACES, other_side
from shared.profile import Profile
from shared.quests import Quest, Stage, can_talk
from shared.world import AITHRA_TILE, DIRECTIONS, FREE_TILES, GRID_HEIGHT, WIDEST, neighbor, tiles_of
from tests.test_multiplayer import create, hello


def reachable(blocked) -> set:
    """Every tile to which somebody can walk from the place where players appear."""
    seen, waiting = {FOREST.spawn}, [FOREST.spawn]
    while waiting:
        tile = waiting.pop()
        for direction in DIRECTIONS:
            target = neighbor(tile, direction, blocked)
            if target and target not in seen:
                seen.add(target)
                waiting.append(target)
    return seen


class ForestMapTest(unittest.TestCase):
    def setUp(self) -> None:
        self.free = {(x, y) for x in range(WIDEST) for y in range(GRID_HEIGHT)} - FOREST.blocked

    def test_everywhere_can_be_reached(self) -> None:
        self.assertEqual(reachable(FOREST.blocked), self.free)
        self.assertGreater(len(FOREST_TREES), 80)

    def test_the_stream_can_be_crossed_only_over_the_bridge(self) -> None:
        clearing = (int(CLEARING[0]), int(CLEARING[1]))
        self.assertIn(clearing, self.free)
        self.assertNotIn(clearing, reachable(FOREST.blocked | tiles_of(BRIDGE)))

    def test_the_way_goes_around_what_stands_in_the_forest(self) -> None:
        tile = FOREST.spawn
        for direction in find_path(tile, FOREST_TREES[0], FOREST.blocked):
            tile = neighbor(tile, direction, FOREST.blocked)
            self.assertIsNotNone(tile)
        self.assertLess(max(abs(a - b) for a, b in zip(tile, FOREST_TREES[0])), 2)

    def test_many_players_can_appear_in_every_place(self) -> None:
        for place in PLACES.values():
            world = World(place)
            tiles = {world.add_player(Profile("Jonas")).position for _ in range(SPAWN_ROWS * 2)}
            self.assertEqual(len(tiles), SPAWN_ROWS * 2)
            self.assertFalse(tiles & place.blocked)

    def test_the_boat_is_near_and_can_be_reached(self) -> None:
        for place, free in ((ISLAND, set(FREE_TILES)), (FOREST, self.free)):
            self.assertTrue([tile for tile in free if place.is_by_boat(tile)])
            self.assertFalse(place.is_by_boat(place.spawn))


class SailingTest(unittest.TestCase):
    def test_only_whoever_finished_the_first_chapter_sails(self) -> None:
        by_boat = next(tile for tile in FREE_TILES if ISLAND.is_by_boat(tile))
        for stage in get_args(Stage):
            world = World()
            player = world.add_player(Profile("Jonas"), quest=Quest(stage))
            self.assertFalse(world.sail(player))  # far from the boat
            player.position = by_boat
            self.assertEqual(world.sail(player), stage == "returned", stage)
            self.assertEqual(player.quest.place, "forest" if stage == "returned" else "island")
            self.assertEqual(player.id in world.units, stage != "returned")

    def test_there_and_back(self) -> None:
        self.assertEqual({other_side(name) for name in PLACES if PLACES[name].boat}, {"island", "forest"})
        quest = Quest("returned", has_food=True)
        self.assertEqual(quest.after_sailing("forest").after_sailing("island"), quest)


class TwoPlacesTest(unittest.TestCase):
    """Two players in the game at the same time."""

    def setUp(self) -> None:
        self.storage = Storage()
        self.game = Game(self.storage, has_enemies=False)

    def test_players_see_only_those_who_are_in_the_same_place(self) -> None:
        with TestClient(create_app(self.game)) as client:
            with client.websocket_connect("/") as first, client.websocket_connect("/") as second:
                hello(first, "Jonas")
                create(first, "Jonas")
                jonas = first.receive_json()["client_id"]
                hello(second, "Ona")
                create(second, "Ona")
                ona = second.receive_json()["client_id"]
                self.assertEqual(first.receive_json()["type"], "spawn")

                self.game.island.units[ona].quest = Quest("warned")
                second.send_json({"type": "drift"})
                init = second.receive_json()
                self.assertEqual((set(init["units"]), init["quest"]["place"]), ({ona}, "forest"))
                self.assertEqual(first.receive_json(), {"type": "leave", "id": ona})

                second.send_json({"type": "move", "direction": "down"})
                self.assertEqual(second.receive_json()["type"], "move")
                second.send_json({"type": "say", "text": "Čia miškas!"})
                said = {"type": "said", "id": ona, "name": "Ona", "text": "Čia miškas!"}
                self.assertEqual(second.receive_json(), said)
                self.assertEqual(first.receive_json(), said)  # nothing about the step, but the words are heard

                boat = min(tile for tile in reachable(FOREST.blocked) if FOREST.is_by_boat(tile))
                self.game.worlds["forest"].units[ona].position = boat
                second.send_json({"type": "sail"})
                init = second.receive_json()
                self.assertEqual((set(init["units"]), init["quest"]["place"]), ({jonas, ona}, "island"))
                self.assertEqual(first.receive_json()["type"], "spawn")

    def test_nobody_talks_to_aithra_from_the_forest(self) -> None:
        with TestClient(create_app(self.game)) as client, client.websocket_connect("/") as socket:
            hello(socket, "Jonas")
            create(socket, "Jonas")
            player = self.game.island.units[socket.receive_json()["client_id"]]
            player.quest = Quest("warned")
            socket.send_json({"type": "drift"})
            socket.receive_json()
            player = self.game.worlds["forest"].units[player.id]
            player.position = AITHRA_TILE
            socket.send_json({"type": "talk"})
            socket.send_json({"type": "move", "direction": "up"})
            self.assertEqual(socket.receive_json()["type"], "move")
            self.assertFalse(player.quest.has_food)

    def test_the_place_is_remembered(self) -> None:
        character = self.storage.create("an account", Profile("Jonas"))
        self.storage.save_progress(character.id, Quest("returned", place="forest"), 5)
        self.assertEqual(self.storage.characters_of("an account")[0].quest.place, "forest")

    def test_old_progress_belongs_to_the_island(self) -> None:
        old = {"stage": "returned", "strokes": [3] * 5, "picked": [True] * 6, "has_food": False}
        character = self.storage.create("an account", Profile("Jonas"))
        with self.storage._database as database:
            database.execute("UPDATE characters SET quest = ? WHERE id = ?", (json.dumps(old), character.id))
        quest = self.storage.characters_of("an account")[0].quest
        self.assertEqual((quest.stage, quest.place, quest.can_sail), ("returned", "island", True))


class HeraclesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(FOREST)
        self.player = self.world.add_player(Profile("Jonas"), quest=Quest("returned", place="forest"))

    def test_players_meet_him_only_when_they_are_near(self) -> None:
        self.assertFalse(self.world.talk(self.player))
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 2
        self.assertTrue(self.world.talk(self.player))
        self.assertTrue(self.player.quest.has_met_heracles)
        self.assertFalse(self.player.quest.knows_skills)  # that is another conversation
        self.assertFalse(self.player.quest.has_food)  # only Aithra gives it

    def test_nobody_walks_through_him(self) -> None:
        self.assertIn(HERACLES_TILE, FOREST.blocked)
        self.assertTrue([tile for tile in reachable(FOREST.blocked) if can_talk(tile, "heracles", Quest())])

    def test_the_meeting_is_not_forgotten_on_the_island(self) -> None:
        quest = self.player.quest.after_talk().after_sailing("island")
        self.assertTrue(quest.has_met_heracles)
        self.assertTrue(quest.after_talk().has_food)

    def test_the_client_knows_about_it(self) -> None:
        state = GameState()
        me = {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": "pitchfork"}
        quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False, "place": "forest", "has_met_heracles": True}
        state.apply_message({"type": "init", "client_id": "me", "units": {"me": me}, "quest": quest, "xp": 0})
        self.assertTrue(state.quest.has_met_heracles)


class ClientPlaceTest(unittest.TestCase):
    def test_the_client_walks_by_the_map_of_its_place(self) -> None:
        state = GameState()
        x, y = FOREST_TREES[0]
        me = {"kind": "player", "position": [x - 1, y], "direction": "down", "hp": 100, "weapon": "pitchfork"}
        for place, stands_at in (("forest", (x - 1, y)), ("island", (x, y))):
            quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False, "place": place}
            state.apply_message({"type": "init", "client_id": "me", "units": {"me": me}, "quest": quest, "xp": 0})
            self.assertEqual(state.place, PLACES[place])
            state.predict_move("right")
            self.assertEqual(state.player.tile, stands_at)


if __name__ == "__main__":
    unittest.main()

import unittest
from dataclasses import replace

from litestar.testing import TestClient

from client.core.state import GameState
from client.story.tasks import task_text
from server.app import create_app
from server.game import Game
from server.storage import Storage
from server.world import World
from shared.cave import CHEESE_RACK, CLUB_TILE, EMBERS, MILK_PAILS, PILLARS, from_wall
from shared.forest import CAVE_DOOR, DOOR_STONE
from shared.pathfinding import find_path
from shared.places import CAVE, FOREST, ISLAND, PLACES
from shared.profile import Profile
from shared.quests import Quest
from shared.world import DIRECTIONS, GRID_HEIGHT, WIDEST, neighbor, tiles_of
from tests.test_multiplayer import create, hello

SEEN = Quest("returned", place="forest", lycaon="told", icarus="seen")


def reachable(place) -> set:
    seen, waiting = {place.spawn}, [place.spawn]
    while waiting:
        tile = waiting.pop()
        for direction in DIRECTIONS:
            target = neighbor(tile, direction, place.blocked)
            if target and target not in seen:
                seen.add(target)
                waiting.append(target)
    return seen


class CaveMapTest(unittest.TestCase):
    def test_everywhere_can_be_reached(self) -> None:
        free = {(x, y) for x in range(WIDEST) for y in range(GRID_HEIGHT)} - CAVE.blocked
        self.assertEqual(reachable(CAVE), free)
        self.assertGreater(len(free), 120)  # enough for a fight

    def test_things_stand_inside_it(self) -> None:
        tiles = {tile for area in (EMBERS, CHEESE_RACK, *PILLARS) for tile in tiles_of(area)} | {*MILK_PAILS, CLUB_TILE}
        for x, y in tiles:
            self.assertGreater(from_wall(x + 0.5, y + 0.5), 0, (x, y))
            self.assertIn((x, y), CAVE.blocked)

    def test_the_door_can_be_reached_from_both_sides(self) -> None:
        for place in (FOREST, CAVE):
            door, = place.doors
            self.assertIn(door.tile, reachable(place))
            self.assertIsNotNone(PLACES[door.leads_to].way_from(place.name))
        self.assertTrue(tiles_of(DOOR_STONE) <= FOREST.blocked)
        self.assertTrue(find_path(FOREST.spawn, CAVE_DOOR, FOREST.blocked))

    def test_the_narrower_places_end_sooner(self) -> None:
        self.assertIsNone(neighbor((39, 20), "right"))
        self.assertIsNotNone(neighbor((39, 16), "right", FOREST.blocked))


class DoorTest(unittest.TestCase):
    def player(self, quest: Quest, place=FOREST):
        self.world = World(place)
        player = self.world.add_player(Profile("Jonas"), quest=quest)
        return player

    def test_it_opens_after_the_story_of_icarus(self) -> None:
        for icarus, is_open in (("none", False), ("ready", False), ("flown", False), ("seen", True)):
            player = self.player(replace(SEEN, icarus=icarus))
            player.position = CAVE_DOOR
            self.assertEqual(self.world.pass_door(player), is_open, icarus)
            self.assertEqual(player.quest.place, "cave" if is_open else "forest")
            self.assertEqual(player.id in self.world.units, not is_open)

    def test_only_near_it(self) -> None:
        player = self.player(SEEN)
        self.assertFalse(self.world.pass_door(player))
        player = self.player(replace(SEEN, place="island"), ISLAND)
        player.position = CAVE_DOOR
        self.assertFalse(self.world.pass_door(player))

    def test_nobody_sails_from_the_cave(self) -> None:
        self.assertFalse(any(CAVE.is_by_boat(tile) for tile in reachable(CAVE)))

    def test_players_come_out_beside_it(self) -> None:
        world = World(FOREST)
        came = [world.add_player(Profile("Jonas"), quest=SEEN, door=FOREST.doors[0]) for _ in range(3)]
        self.assertEqual(came[0].position, CAVE_DOOR)
        self.assertEqual(len({player.position for player in came}), 3)
        self.assertTrue(all(FOREST.is_free(player.position) for player in came))
        came[0].comes_through = None
        world._appear(came[0])  # after a defeat
        self.assertEqual(came[0].position, FOREST.spawn)

    def test_the_task(self) -> None:
        self.assertEqual(task_text(SEEN, 5, False, False), "Apžiūrėk olą tako gale")
        self.assertEqual(task_text(replace(SEEN, place="island"), 5, False, False), "Plauk valtimi į mišką")
        inside = SEEN.after_door("cave")
        self.assertEqual(task_text(inside, 5, False, False), "")
        self.assertEqual(task_text(inside.after_door("forest"), 5, False, False), "Grįžk į olą tako gale")
        self.assertEqual(task_text(inside.after_story().after_door("forest"), 5, False, False), "Nunešk kailį prie valties")
        self.assertFalse(inside.after_door("forest").seeks_cave)

    def test_in_and_out_over_the_network(self) -> None:
        storage = Storage()
        game = Game(storage, has_enemies=False)
        with TestClient(create_app(game)) as client, client.websocket_connect("/") as socket:
            hello(socket, "Jonas")
            create(socket, "Jonas")
            me = socket.receive_json()["client_id"]
            game.island.units[me].quest = Quest("warned")
            socket.send_json({"type": "drift"})
            socket.receive_json()
            player = game.worlds["forest"].units[me]
            player.quest, player.position = SEEN, CAVE_DOOR
            for place, units in (("cave", CAVE), ("forest", FOREST)):
                socket.send_json({"type": "door"})
                init = socket.receive_json()
                self.assertEqual(init["quest"]["place"], place)
                self.assertEqual(tuple(init["units"][me]["position"]), units.doors[0].tile)
                self.assertEqual(init["units"][me]["direction"], units.doors[0].way_in)
                state = GameState()
                state.apply_message(init)
                self.assertTrue(state.quest.has_seen_cave)
                self.assertIs(state.place, units)


if __name__ == "__main__":
    unittest.main()

"""The end of the second chapter: the fleece, Icarus by the boat, and sailing to Crete. Also entering the game."""
import unittest
from dataclasses import replace
from unittest.mock import patch

from litestar.testing import TestClient

from client.core.state import GameState
from client.scenes.entrance import Entrance
from client.story.tasks import task_text
from server.app import create_app
from server.game import Game
from server.storage import Storage
from server.world import World
from shared.forest import SHORE_TILE
from shared.pathfinding import find_path
from shared.places import CAVE, FOREST
from shared.profile import Profile
from shared.quests import Quest, can_talk, place_of

from tests.test_multiplayer import create, hello

IN_CAVE = Quest(
    "returned", place="cave", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="told", wolves_beaten=4,
    lycaon="told", icarus="seen", feathers=(True,) * 5, has_wax=True, has_seen_cave=True, knows_father=True,
)
OUTSIDE = replace(IN_CAVE, place="forest")
ABOARD = replace(OUTSIDE, icarus="aboard")
DEPARTED = replace(OUTSIDE, icarus="departed", crete="told")
BY_BOAT = 9, 2


class DepartureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(FOREST)
        self.player = self.world.add_player(Profile("Jonas"), quest=OUTSIDE)
        self.player.position = BY_BOAT

    def test_the_fleece_becomes_the_sail(self) -> None:
        self.assertEqual([q.has_fleece for q in (IN_CAVE, OUTSIDE, ABOARD, DEPARTED)], [False, True, True, False])
        self.assertFalse(replace(OUTSIDE, knows_father=False).has_fleece)

    def test_icarus_waits_by_the_boat(self) -> None:
        self.assertEqual(place_of("icarus", OUTSIDE), SHORE_TILE)
        self.assertFalse(OUTSIDE.is_icarus_in_bush)
        self.assertTrue(replace(OUTSIDE, knows_father=False).is_icarus_in_bush)
        self.assertTrue(FOREST.is_free(SHORE_TILE))  # for others he is still in the bush
        self.assertTrue(find_path(FOREST.spawn, BY_BOAT, FOREST.blocked | {SHORE_TILE}))
        self.assertTrue(FOREST.is_by_boat(BY_BOAT) and can_talk(BY_BOAT, "icarus", OUTSIDE))

    def test_only_who_sees_him_there_walks_around_him(self) -> None:
        state = GameState()
        state.quest = OUTSIDE
        self.assertIn(SHORE_TILE, state.blocked)
        state.quest = replace(OUTSIDE, knows_father=False)
        self.assertNotIn(SHORE_TILE, state.blocked)

    def test_nobody_sails_to_crete_alone(self) -> None:
        self.assertFalse(self.world.depart(self.player))
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest.icarus, "aboard")
        self.assertFalse(self.world.talk(self.player))
        self.assertTrue(self.world.depart(self.player))
        self.assertTrue(self.player.quest.has_departed)
        self.assertFalse(self.world.depart(self.player))

    def test_only_from_the_boat(self) -> None:
        self.player.quest, self.player.position = ABOARD, FOREST.spawn
        self.assertFalse(self.world.depart(self.player))
        self.player.position = BY_BOAT
        self.player.hp = 0
        self.assertFalse(self.world.depart(self.player))

    def test_the_other_ways_stay_open(self) -> None:
        for quest in (ABOARD, DEPARTED):
            self.assertTrue(quest.can_enter_cave and quest.can_sail)
            self.assertFalse(quest.seeks_cave)

    def test_the_task(self) -> None:
        for quest, words in (
            (IN_CAVE, ""), (OUTSIDE, "Nunešk kailį prie valties"), (replace(OUTSIDE, place="island"), "Plauk valtimi į mišką"),
            (ABOARD, "Lipk į valtį"), (DEPARTED, "Plauk valtimi į Kretą"),
        ):
            self.assertEqual(task_text(quest, 6, False, False), words)

    def test_over_the_network(self) -> None:
        game = Game(Storage(), has_enemies=False)
        with TestClient(create_app(game)) as client, client.websocket_connect("/") as socket:
            hello(socket, "Jonas")
            create(socket, "Jonas")
            me = socket.receive_json()["client_id"]
            game.island.units[me].quest = Quest("warned")
            socket.send_json({"type": "drift"})
            socket.receive_json()
            player = game.worlds["forest"].units[me]
            player.quest, player.position = ABOARD, BY_BOAT
            socket.send_json({"type": "depart"})
            answer = socket.receive_json()
            self.assertEqual(answer["type"], "init")
            quest = GameState._read_quest(answer["quest"])
            self.assertEqual((quest.has_departed, quest.place, quest.crete), (True, "crete", "landed"))
            self.assertIn(me, game.worlds["crete"].units)
            self.assertNotIn(me, game.worlds["forest"].units)


class FakeCurtain:
    def __init__(self, line, when_dark, fade_time, dark_time, when_opens) -> None:
        self.when_dark, self.when_opens, self.waited = when_dark, when_opens, 0
        self.line = type("Line", (), {"text": line})()

    def wait(self) -> None:
        self.waited += 1


class EntranceTest(unittest.TestCase):
    def test_the_server_hears_only_when_the_place_is_ready(self) -> None:
        parts, asked = [False, False, True], []
        entrance = Entrance(prepare=lambda place: parts.pop(0))
        with patch("client.scenes.entrance.Curtain", FakeCurtain):
            entrance.begin(CAVE.name, on_ready=lambda: asked.append(True))
        entrance.refresh()
        self.assertEqual(len(parts), 3)  # it is not dark yet
        curtain = entrance._curtain
        curtain.when_dark()
        for expected in (0, 0, 1, 1):
            entrance.refresh()
            self.assertEqual(len(asked), expected)
        self.assertEqual(curtain.waited, 3)
        self.assertTrue(entrance.is_under_way)
        curtain.when_opens()
        self.assertFalse(entrance.is_under_way)


if __name__ == "__main__":
    unittest.main()

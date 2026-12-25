import unittest

from litestar.testing import TestClient

from server.world import World
from shared.profile import Profile
from shared.quests import STROKE_TIME, STROKES_PER_PILE, HayQuest
from shared.world import AITHRA_TILE, HAY_TILES, PITCHFORK_TILE
from tests.test_multiplayer import hello, join, peaceful_app


def beside(tile):
    return tile[0], tile[1] - 1


class HayQuestTest(unittest.TestCase):
    def setUp(self):
        self.world = World()
        self.player = self.world.add_player(Profile("Testas"))
        self.now = 100.0

    def rake(self, pile):
        self.now += STROKE_TIME
        return self.world.rake(self.player, pile, self.now)

    def talk(self):
        self.player.position = beside(AITHRA_TILE)
        return self.world.talk(self.player)

    def take_pitchfork(self):
        x, y = PITCHFORK_TILE
        self.player.position = (x, y + 1)
        return self.world.take_pitchfork(self.player)

    def test_pitchfork_only_after_talking(self):
        self.assertFalse(self.take_pitchfork())
        self.talk()
        self.assertFalse(self.world.take_pitchfork(self.player))  # too far
        self.assertFalse(self.player.info().is_armed)
        self.assertTrue(self.take_pitchfork())
        self.assertTrue(self.player.info().is_armed)
        self.assertFalse(self.take_pitchfork())  # only once

    def test_the_whole_task(self):
        self.assertTrue(self.talk())
        self.assertTrue(self.take_pitchfork())
        for pile, tile in enumerate(HAY_TILES):
            self.assertEqual(self.player.quest.stage, "raking")
            self.player.position = beside(tile)
            for _ in range(STROKES_PER_PILE):
                self.assertTrue(self.rake(pile))
            self.assertFalse(self.rake(pile))  # nothing left here
        self.assertEqual(self.player.quest.stage, "raked")
        self.assertTrue(self.talk())
        self.assertEqual(self.player.quest.stage, "done")
        self.assertFalse(self.talk())  # only once

    def test_no_work_before_talking_to_aithra(self):
        self.player.position = beside(HAY_TILES[0])
        self.assertFalse(self.rake(0))
        self.assertFalse(self.world.talk(self.player))  # she is too far to hear

    def test_cannot_rake_from_afar_too_fast_or_dead(self):
        self.talk()
        self.take_pitchfork()
        self.assertFalse(self.rake(0))
        self.player.position = beside(HAY_TILES[0])
        self.assertTrue(self.rake(0))
        self.assertFalse(self.world.rake(self.player, 0, self.now + 0.1))
        self.world.set_hp(self.player, 0)
        self.assertFalse(self.rake(0))

    def test_every_player_has_their_own_hay(self):
        other = self.world.add_player(Profile("Kitas"))
        self.talk()
        self.take_pitchfork()
        self.player.position = beside(HAY_TILES[0])
        self.rake(0)
        self.assertEqual(other.quest, HayQuest())


class SavedQuestTest(unittest.TestCase):
    def test_progress_is_remembered_after_leaving(self):
        app = peaceful_app()
        with TestClient(app) as client:
            with client.websocket_connect("/") as socket:
                init = join(socket)
                self.assertEqual(init["quest"]["stage"], "new")
                for bad in (-1, len(HAY_TILES), "x"):
                    socket.send_json({"type": "rake", "pile": bad})
                x, y = init["units"][init["client_id"]]["position"]
                goal = beside(AITHRA_TILE)
                steps = [("right", goal[0] - x), ("down", goal[1] - y)]
                for direction, count in steps:
                    for _ in range(count):
                        socket.send_json({"type": "move", "direction": direction})
                        socket.receive_json()
                socket.send_json({"type": "talk"})
                message = socket.receive_json()
                self.assertEqual((message["type"], message["quest"]["stage"]), ("quest", "fetching"))
            with client.websocket_connect("/") as socket:
                character_id = hello(socket, "Testas")["Testas"]
                socket.send_json({"type": "play", "character_id": character_id})
                self.assertEqual(socket.receive_json()["quest"]["stage"], "fetching")


if __name__ == "__main__":
    unittest.main()

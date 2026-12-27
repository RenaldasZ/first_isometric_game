import unittest

from litestar.testing import TestClient

from server.world import World
from shared.profile import Profile
from shared.quests import FOOD_HEALING, PICK_TIME, STROKE_TIME, STROKES_PER_PILE, Quest, picking_place
from shared.world import AITHRA_TILE, BLOCKED_TILES, HAY_TILES, PITCHFORK_TILE, VEGETABLES
from tests.test_multiplayer import hello, join, peaceful_app


def beside(tile):
    return tile[0], tile[1] - 1


class MorningWorkTest(unittest.TestCase):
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

    def pick(self, vegetable):
        self.now += PICK_TIME
        self.player.position = picking_place(vegetable)
        return self.world.pick(self.player, vegetable, self.now)

    def finish_vegetables(self):
        self.talk()
        for vegetable in range(len(VEGETABLES)):
            self.pick(vegetable)
        self.now += PICK_TIME
        self.talk()

    def take_pitchfork(self):
        x, y = PITCHFORK_TILE
        self.player.position = (x, y + 1)
        return self.world.take_pitchfork(self.player)

    def test_vegetables_come_first_and_food_is_the_reward(self):
        self.assertFalse(self.pick(0))  # Aithra has not asked yet
        self.assertTrue(self.talk())
        self.assertFalse(self.talk())  # the basket is still empty
        for vegetable in range(len(VEGETABLES)):
            self.assertEqual(self.player.quest.stage, "picking")
            self.assertTrue(self.pick(vegetable))
            self.assertFalse(self.pick(vegetable))  # it is already in the basket
        self.assertEqual(self.player.quest.stage, "picked")
        self.assertFalse(self.player.quest.has_food)
        self.assertTrue(self.talk())
        self.assertEqual(self.player.quest.stage, "fetching")
        self.assertTrue(self.player.quest.has_food)
        self.assertFalse(self.player.is_armed)

    def test_cannot_pick_from_afar_too_fast_or_dead(self):
        self.talk()
        self.assertFalse(self.world.pick(self.player, 0, self.now))
        self.assertTrue(self.pick(0))
        self.player.position = picking_place(1)
        self.assertFalse(self.world.pick(self.player, 1, self.now + 0.1))
        self.world.set_hp(self.player, 0)
        self.assertFalse(self.pick(1))

    def test_there_is_room_to_stand_at_every_vegetable(self):
        for vegetable, (tile, _) in enumerate(VEGETABLES):
            self.assertIn(tile, BLOCKED_TILES)
            self.assertNotIn(picking_place(vegetable), BLOCKED_TILES)

    def test_food_heals_once_and_is_not_wasted(self):
        self.world.set_hp(self.player, 10)
        self.assertFalse(self.world.eat(self.player))  # nothing to eat yet
        self.finish_vegetables()
        self.world.set_hp(self.player, 100)
        self.assertFalse(self.world.eat(self.player))
        self.world.set_hp(self.player, 10)
        self.assertTrue(self.world.eat(self.player))
        self.assertEqual(self.player.hp, 10 + FOOD_HEALING)
        self.assertFalse(self.world.eat(self.player))

    def eat(self):
        self.world.set_hp(self.player, 10)
        return self.world.eat(self.player)

    def test_aithra_gives_new_food_only_when_the_old_is_eaten(self):
        self.finish_vegetables()
        self.assertFalse(self.talk())  # the bundle is still full
        for _ in range(2):
            self.assertTrue(self.eat())
            self.assertTrue(self.talk())
            self.assertTrue(self.player.quest.has_food)
            self.assertEqual(self.player.quest.stage, "fetching")  # the task stays the same

    def test_no_food_before_the_vegetables_are_picked(self):
        self.talk()
        self.assertFalse(self.talk())
        self.assertFalse(self.player.quest.has_food)

    def test_news_about_the_hay_comes_before_new_food(self):
        self.player.quest = Quest(stage="raked")
        self.assertTrue(self.talk())
        self.assertEqual(self.player.quest, Quest(stage="done"))
        self.assertTrue(self.talk())
        self.assertEqual(self.player.quest, Quest(stage="done", has_food=True))

    def test_the_dead_do_not_eat(self):
        self.finish_vegetables()
        self.world.set_hp(self.player, 0)
        self.assertFalse(self.world.eat(self.player))

    def test_pitchfork_only_after_talking(self):
        self.assertFalse(self.take_pitchfork())
        self.finish_vegetables()
        self.assertFalse(self.world.take_pitchfork(self.player))  # too far
        self.assertIsNone(self.player.info().weapon)
        self.assertTrue(self.take_pitchfork())
        self.assertEqual(self.player.info().weapon, "pitchfork")
        self.assertFalse(self.take_pitchfork())  # only once

    def test_the_whole_task(self):
        self.finish_vegetables()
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
        self.finish_vegetables()
        self.take_pitchfork()
        self.assertFalse(self.rake(0))
        self.player.position = beside(HAY_TILES[0])
        self.assertTrue(self.rake(0))
        self.assertFalse(self.world.rake(self.player, 0, self.now + 0.1))
        self.world.set_hp(self.player, 0)
        self.assertFalse(self.rake(0))

    def test_every_player_has_their_own_hay(self):
        other = self.world.add_player(Profile("Kitas"))
        self.finish_vegetables()
        self.take_pitchfork()
        self.player.position = beside(HAY_TILES[0])
        self.rake(0)
        self.assertEqual(other.quest, Quest())


class SavedQuestTest(unittest.TestCase):
    def test_progress_is_remembered_after_leaving(self):
        app = peaceful_app()
        with TestClient(app) as client:
            with client.websocket_connect("/") as socket:
                init = join(socket)
                self.assertEqual(init["quest"]["stage"], "new")
                for bad in (-1, 99, "x"):
                    socket.send_json({"type": "rake", "pile": bad})
                    socket.send_json({"type": "pick", "vegetable": bad})
                x, y = init["units"][init["client_id"]]["position"]
                goal = beside(AITHRA_TILE)
                steps = [("right", goal[0] - x), ("down", goal[1] - y)]
                for direction, count in steps:
                    for _ in range(count):
                        socket.send_json({"type": "move", "direction": direction})
                        socket.receive_json()
                socket.send_json({"type": "talk"})
                message = socket.receive_json()
                self.assertEqual((message["type"], message["quest"]["stage"]), ("progress", "picking"))
            with client.websocket_connect("/") as socket:
                character_id = hello(socket, "Testas")["Testas"]
                socket.send_json({"type": "play", "character_id": character_id})
                self.assertEqual(socket.receive_json()["quest"]["stage"], "picking")


if __name__ == "__main__":
    unittest.main()

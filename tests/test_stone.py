import unittest

from client.story.conversations import AITHRA_TASK
from client.story.tasks import task_text, task_title
from server.messages import HeaveEvent
from server.world import World
from shared.profile import Profile
from shared.quests import HEAVE_TIME, Quest
from shared.world import AITHRA_TILE, BLOCKED_TILES, FREE_TILES, HEAVE_TILE, SPAWN_TILE, STONE, tiles_of
from shared.pathfinding import find_path


class StoneTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World()
        self.player = self.world.add_player(Profile("Jonas"), quest=Quest("told", has_food=True))
        self.player.position = HEAVE_TILE
        self.world.take_events()

    def test_the_place_in_front_of_it_can_be_reached(self) -> None:
        self.assertTrue(tiles_of(STONE) <= BLOCKED_TILES)
        self.assertIn(HEAVE_TILE, FREE_TILES)
        self.assertIn((HEAVE_TILE[0], HEAVE_TILE[1] - 1), tiles_of(STONE))
        self.assertTrue(find_path(SPAWN_TILE, HEAVE_TILE))

    def test_the_story_goes_on_after_the_first_attempt(self) -> None:
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertEqual(self.world.take_events(), [HeaveEvent(id=self.player.id)])
        self.assertEqual(self.player.quest.stage, "tried")
        self.player.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest, Quest("growing", has_food=True))
        self.player.position = HEAVE_TILE
        self.assertTrue(self.world.heave(self.player, 200))  # again, but it is still too heavy
        self.assertEqual(self.player.quest.stage, "growing")

    def test_when_nobody_can_lift_it(self) -> None:
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertFalse(self.world.heave(self.player, 100 + HEAVE_TIME / 2))  # the hands are still busy
        self.player.position = (HEAVE_TILE[0] + 1, HEAVE_TILE[1])
        self.assertFalse(self.world.heave(self.player, 200))
        self.player.position = HEAVE_TILE
        for stage in ("new", "raking", "done", "won"):  # Aithra has not told about it yet
            self.player.quest = Quest(stage)
            self.assertFalse(self.world.heave(self.player, 300), stage)

    def test_the_shell_and_the_pitchfork_are_not_lost(self) -> None:
        for stage in ("told", "tried", "growing"):
            self.assertTrue(Quest(stage).can_call_cyclops and Quest(stage).has_pitchfork, stage)

    def test_every_stage_has_words(self) -> None:
        for stage in ("told", "tried"):
            self.assertIn(stage, AITHRA_TASK)
        for stage in ("told", "tried", "growing"):
            self.assertTrue(task_text(Quest(stage), False, False) and task_title(Quest(stage), False))
            self.assertIn("ciklopą", task_text(Quest(stage), True, True))


if __name__ == "__main__":
    unittest.main()

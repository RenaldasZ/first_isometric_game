import unittest
from dataclasses import replace

from client.core.state import GameState
from client.story.tasks import task_text
from server.world import World
from shared.forest import CLEARING, FOREST_TREES, HERACLES_TILE, ICARUS_TILE, PATHS, distance_to_line
from shared.pathfinding import find_path
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import Quest, can_talk
from shared.units import distance

SEEKING = Quest(
    "returned", place="forest", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="told", wolves_beaten=4, lycaon="told",
)
NEAR_HIM = ICARUS_TILE[0] - 1, ICARUS_TILE[1] + 1


class IcarusTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(FOREST)
        self.player = self.world.add_player(Profile("Jonas"), quest=SEEKING)
        self.player.position = NEAR_HIM

    def test_he_sits_under_a_tree_by_the_third_path(self) -> None:
        self.assertLess(min(distance(ICARUS_TILE, tree) for tree in FOREST_TREES), 2)
        self.assertLess(distance_to_line(PATHS[2], ICARUS_TILE[0] + 0.5, ICARUS_TILE[1] + 0.5), 2)
        self.assertIn(ICARUS_TILE, FOREST.blocked)
        self.assertTrue(find_path((int(CLEARING[0]), int(CLEARING[1])), NEAR_HIM, FOREST.blocked))

    def test_the_first_conversation_happens_once(self) -> None:
        self.assertTrue(self.world.talk(self.player))
        self.assertTrue(self.player.quest.has_met_icarus)
        self.assertFalse(self.world.talk(self.player))

    def test_nobody_meets_him_before_the_end_of_lycaon(self) -> None:
        self.player.quest = replace(SEEKING, lycaon="beaten")
        self.assertFalse(self.world.talk(self.player))
        self.assertEqual(self.player.quest.lycaon, "beaten")  # that was not Heracles

    def test_heracles_does_not_answer_for_him(self) -> None:
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        self.assertFalse(self.world.talk(self.player))
        self.assertFalse(self.player.quest.has_met_icarus)
        self.assertFalse(can_talk(self.player.position, "icarus"))

    def test_nobody_talks_with_him_from_the_island(self) -> None:
        self.player.quest = replace(SEEKING, place="island")
        self.assertFalse(self.world.talk(self.player))

    def test_the_task(self) -> None:
        self.assertEqual(task_text(SEEKING, 5, False, False), "Apžiūrėk taką už nuvirtusio medžio")
        self.assertEqual(task_text(replace(SEEKING, place="island"), 5, False, False), "Plauk valtimi į mišką")
        self.assertEqual(task_text(replace(SEEKING, icarus="met"), 5, False, False), "")

    def test_the_client_knows_about_it(self) -> None:
        state = GameState()
        me = {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": "trident"}
        quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False, "place": "forest", "lycaon": "told", "icarus": "met"}
        state.apply_message({"type": "init", "client_id": "me", "units": {"me": me}, "quest": quest, "xp": 0})
        self.assertTrue(state.quest.has_met_icarus)


if __name__ == "__main__":
    unittest.main()

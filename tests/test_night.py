import unittest
from typing import get_args

from client.world.light import EVENING, SUN_SETS_AT, tints, way_to_light
from shared.quests import Quest, Stage


class NightTest(unittest.TestCase):
    def test_night_comes_after_the_talk_about_the_collar(self) -> None:
        self.assertEqual([stage for stage in get_args(Stage) if Quest(stage).is_night], ["warned"])
        self.assertFalse(Quest("proved").is_night)
        self.assertTrue(Quest("proved").after_talk().is_night)

    def test_day_begins_with_full_light(self) -> None:
        self.assertEqual(tints(0), ((1, 1, 1), (1, 1, 1)))

    def test_colors_change_without_jumps(self) -> None:
        for i in range(200):
            for old, new in zip(tints(i / 200), tints((i + 1) / 200)):
                self.assertTrue(all(abs(a - b) < 0.05 for a, b in zip(old, new)), i)
        self.assertEqual(tints(1), EVENING[-1][1:])

    def test_sun_goes_down_and_changes_into_the_moon_in_darkness(self) -> None:
        heights = [way_to_light(SUN_SETS_AT * i / 20).y for i in range(20)]
        self.assertEqual(heights, sorted(heights, reverse=True))
        self.assertGreater(min(heights), 0)
        self.assertEqual(tints(SUN_SETS_AT)[0], (0, 0, 0))
        self.assertAlmostEqual(way_to_light(1).length(), 1, places=2)


if __name__ == "__main__":
    unittest.main()

import unittest

from client.core.unit import Unit
from shared.units import STATS

TILE_TIME = 1 / STATS["player"].speed


class UnitTest(unittest.TestCase):
    def test_walks_through_tiles_without_losing_time(self):
        unit = Unit((5, 5))
        unit.move_to((6, 5))
        unit.move_to((6, 6))
        unit.update(TILE_TIME * 1.5)
        self.assertEqual(unit.position, (6, 5.5))
        self.assertEqual(unit.looks_toward, (0, 1))

    def test_next_step_can_be_chosen_before_arriving(self):
        unit = Unit((5, 5))
        unit.move_to((6, 5))
        self.assertFalse(unit.is_ready_for_step)
        unit.update(TILE_TIME * 0.6)
        self.assertTrue(unit.is_ready_for_step)

    def test_correction_replaces_planned_steps(self):
        unit = Unit((5, 5))
        unit.move_to((6, 5))
        unit.move_to((7, 5))
        unit.correct((5, 5))
        unit.update(TILE_TIME)
        self.assertEqual(unit.position, (5, 5))
        self.assertFalse(unit.is_moving)


    def test_player_slows_down_only_at_the_end(self):
        unit = Unit((0, 0))
        steps, paces = 0, []
        while unit.is_moving or not steps:
            if unit.is_ready_for_step and steps < 4:
                steps += 1
                unit.move_to((steps, 0))
            unit.update(1 / 60)
            paces.append((unit.position[0], unit.pace))
        self.assertTrue(all(pace == 1 for x, pace in paces if x < 3.5))
        self.assertLess(paces[-1][1], 0.5)
        self.assertEqual(unit.position, (4, 0))
        unit.update(1 / 60)
        self.assertEqual(unit.pace, 0)

    def test_standing_somewhere_at_once_ends_the_walk(self) -> None:
        unit = Unit((0, 0), kind="aithra")
        unit.move_to((5, 5))
        unit.update(0.1)
        unit.stand_at((9, 9))
        self.assertEqual((unit.tile, unit.position, unit.pace), ((9, 9), (9, 9), 0))
        self.assertFalse(unit.is_moving)


if __name__ == "__main__":
    unittest.main()

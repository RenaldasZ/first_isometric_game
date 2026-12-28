import unittest
from math import sqrt

from client.scenes.arrival import (
    BASKET_TILE, COMES_AT, VIEWS, WAVE_AT, WAVE_LEFT_AT, WAVE_STOPS_AT, basket_along, tide_at, view_at,
)
from client.world.sea import CALM, water_height
from client.world.terrain import WATER_LEVEL

MOMENTS = [i / 20 for i in range(20 * 30)]


class ArrivalTest(unittest.TestCase):
    def test_the_basket_comes_from_the_sea_and_stays_on_the_sand(self) -> None:
        ways = [basket_along(moment) for moment in MOMENTS]
        self.assertEqual(ways, sorted(ways))
        self.assertLess(ways[0], -5)
        self.assertAlmostEqual(ways[-1], (sum(BASKET_TILE) + 1) / sqrt(2))
        self.assertTrue(all(new - old < 0.7 for old, new in zip(ways, ways[1:])))  # no jumps

    def test_water_carries_the_basket_all_the_way(self) -> None:
        for moment in MOMENTS:
            if WAVE_AT + 2 < moment < WAVE_STOPS_AT:
                place = basket_along(moment) / sqrt(2)
                self.assertGreater(water_height(tide_at(moment), place, -place), 0, moment)

    def test_the_sea_is_calm_before_and_after_the_wave(self) -> None:
        self.assertEqual(tide_at(0), CALM)
        self.assertEqual(tide_at(WAVE_LEFT_AT + 1), CALM)
        x, y = BASKET_TILE
        self.assertAlmostEqual(water_height(tide_at(COMES_AT + 1), x + 0.5, -y - 0.5), WATER_LEVEL, places=2)

    def test_the_camera_moves_without_jumps(self) -> None:
        self.assertEqual(view_at(0), (VIEWS[0].place, VIEWS[0].size))
        for before, after in zip(MOMENTS, MOMENTS[1:]):
            (old_place, old_size), (place, size) = view_at(before), view_at(after)
            self.assertLess(abs(size - old_size), 0.2)
            self.assertLess(max(abs(a - b) for a, b in zip(old_place, place)), 0.2)


if __name__ == "__main__":
    unittest.main()

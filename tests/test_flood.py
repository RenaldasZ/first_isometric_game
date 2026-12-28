import unittest

from client.scenes.flood import EBB, LEAVING_TIME, SPEAKS_AT, STOPS_AT, WAVE_AT, tide_at
from client.world.sea import CALM, water_height
from client.world.terrain import WATER_LEVEL
from shared.world import AITHRA_TILE, BOAT, FIRE_TILE, HOUSE, Tile


def height(tile: Tile, age: float, leaving: float = 0.0) -> float:
    return water_height(tide_at(age, leaving), tile[0] + 0.5, -tile[1] - 0.5)


class FloodTest(unittest.TestCase):
    def test_begins_and_ends_with_the_usual_sea(self) -> None:
        self.assertEqual(tide_at(0, 0), CALM)
        for tile in ((-8, -8), (3, 3), (20, 20), (45, 45)):
            self.assertAlmostEqual(water_height(CALM, *tile), WATER_LEVEL)
            self.assertAlmostEqual(height(tile, SPEAKS_AT + 20, LEAVING_TIME), WATER_LEVEL, places=2)

    def test_sea_draws_back_before_the_wave(self) -> None:
        self.assertAlmostEqual(height((-3, -3), WAVE_AT - 0.1), WATER_LEVEL - EBB)

    def test_wave_covers_the_shore_but_not_the_village(self) -> None:
        for tile in ((2, 2), BOAT[:2], (12, 12)):
            self.assertGreater(height(tile, STOPS_AT), 0.3)
        for age in range(0, 60):
            for tile in (FIRE_TILE, AITHRA_TILE, HOUSE[:2]):
                self.assertLess(height(tile, age), 0)

    def test_water_does_not_jump(self) -> None:
        times = [(i / 20, 0.0) for i in range(int(SPEAKS_AT * 20))]
        times += [(SPEAKS_AT + i / 20, i / 20) for i in range(int(LEAVING_TIME * 20))]
        for tile in ((-6, -6), (5, 5), (14, 14), (38, 20)):
            heights = [height(tile, *moment) for moment in times] + [WATER_LEVEL]
            self.assertLess(max(abs(a - b) for a, b in zip(heights, heights[1:])), 1.0, tile)


if __name__ == "__main__":
    unittest.main()

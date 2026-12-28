import unittest
from typing import get_args

from ursina import Vec3

from client.scenes.flood import (
    EBB, FLOATS_AT, LEAVING_TIME, SECOND_SPEED, SECOND_STARTS, SPEAKS_AT, STOPS_AT, WAVE_AT, tide_at,
)
from client.world.castaway import shaft_way
from client.world.sea import CALM, water_height
from client.world.terrain import WATER_LEVEL
from server.world import World
from shared.profile import Profile
from shared.quests import Quest, Stage, weapon_of
from shared.world import AITHRA_TILE, BOAT, FIRE_TILE, HOUSE, SPAWN_TILE, Tile


def height(tile: Tile, age: float, leaving: float = 0.0, second: float | None = None) -> float:
    return water_height(tide_at(age, leaving, second), tile[0] + 0.5, -tile[1] - 0.5)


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

    def test_second_wave_covers_everything(self) -> None:
        for tile in (FIRE_TILE, AITHRA_TILE, HOUSE[:2], (30, 30)):
            comes_in = (sum(tile) / 2 ** 0.5 - SECOND_STARTS) / SECOND_SPEED
            self.assertLess(height(tile, SPEAKS_AT + 1, second=0), 0)
            self.assertGreater(height(tile, SPEAKS_AT + 1, second=comes_in + 1), FLOATS_AT, tile)


class TakingWeaponTest(unittest.TestCase):
    def test_the_lower_end_of_a_shaft_stays_on_the_ground(self) -> None:
        length = 1.06
        for height in (0.05, 0.3, 0.7, 1.0, length):
            way = shaft_way(height, length, Vec3(0.2, 0.1, 1))
            self.assertAlmostEqual(way.length(), 1, places=5)
            self.assertAlmostEqual(height - way.y * length, 0, places=5)
        self.assertAlmostEqual(way.y, 1, places=5)  # in the end it stands upright


class EndOfChapterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World()

    def test_the_wave_leaves_the_player_on_the_shore(self) -> None:
        player = self.world.add_player(Profile("Jonas"), quest=Quest("warned"))
        player.position, player.hp = FIRE_TILE, 5
        weapon = player.weapon
        self.world.take_events()
        self.assertTrue(self.world.drift(player))
        self.assertEqual((player.position, player.hp), (SPAWN_TILE, player.stats.max_hp))
        self.assertEqual([event.type for event in self.world.take_events()], ["spawn"])  # everybody sees them there
        self.assertEqual((player.quest.stage, player.weapon), ("returned", weapon))
        self.assertFalse(player.quest.is_night)
        self.assertFalse(self.world.drift(player))  # it comes only once

    def test_only_the_last_night_brings_it(self) -> None:
        for stage in get_args(Stage):
            player = self.world.add_player(Profile("Jonas"), quest=Quest(stage))
            self.assertEqual(self.world.drift(player), stage == "warned", stage)

    def test_life_goes_on_after_it(self) -> None:
        quest = Quest("returned")
        self.assertTrue(quest.can_call_cyclops and quest.meets_boars and quest.gets_more_food)
        self.assertEqual(weapon_of(quest, Profile("Jonas")), weapon_of(Quest("warned"), Profile("Jonas")))
        self.assertEqual(quest.after_talk(), Quest("returned", has_food=True))
        self.assertEqual(Quest("returned", has_food=True).after_talk(), Quest("returned", has_food=True))


if __name__ == "__main__":
    unittest.main()

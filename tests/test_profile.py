import unittest
from typing import get_args

from server.world import HEAL_PAUSE, World
from shared.profile import Gender, Keepsake, Profile, is_good_name
from shared.units import STATS, stats_of


class ProfileTest(unittest.TestCase):
    def test_names(self):
        for name in ("Ąžuolas", "Jo", "Ona Marija", "D'Artas", "Karys-7"):
            self.assertTrue(is_good_name(name), name)

    def test_every_keepsake_makes_exactly_one_thing_better(self):
        plain = vars(STATS["player"])
        for keepsake in get_args(Keepsake):
            changed = vars(stats_of("player", Profile("Testas", keepsake=keepsake)))
            better = [key for key in plain if changed[key] != plain[key]]
            self.assertEqual(len(better), 1, keepsake)
            self.assertGreater(changed[better[0]], plain[better[0]])

    def test_a_heroine_is_as_strong_as_a_hero(self):
        hero, heroine = (stats_of("player", Profile("Testas", gender=gender)) for gender in get_args(Gender))
        self.assertEqual(hero, heroine)

    def test_the_shell_heals_faster(self):
        world = World()
        healed = {}
        for keepsake in ("shell", "feather"):
            player = world.add_player(Profile("Testas", keepsake=keepsake))
            world.set_hp(player, 50)
            world.tick(100.0)
            world.tick(100.0 + HEAL_PAUSE)
            healed[keepsake] = player.hp - 50
        self.assertEqual(healed, {"shell": 16, "feather": 10})


if __name__ == "__main__":
    unittest.main()

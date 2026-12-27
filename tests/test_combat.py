import unittest

from server.enemy import CYCLOPS_HOME, GIVES_UP_AT, add_cyclops
from server.messages import AttackEvent, HpEvent
from server.world import World
from shared.profile import Profile
from shared.quests import Quest
from shared.units import STATS, distance
from shared.world import AITHRA_TILE, SPAWN_TILE

PLAYER = STATS["player"]
CYCLOPS = STATS["cyclops"]


class CombatTest(unittest.TestCase):
    def setUp(self):
        self.world = World()
        self.enemy = add_cyclops(self.world)
        self.cyclops = self.enemy.unit
        self.player = self.world.add_player(Profile("Testas"), quest=Quest("done"))
        self.cyclops.came_for.add(self.player.id)
        self.now = 100.0

    def put_player_beside_cyclops(self):
        x, y = self.cyclops.position
        self.player.position = (x + 1, y)

    def run_time(self, seconds, enemy_thinks=False):
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            if enemy_thinks:
                self.enemy.think(self.now)

    def test_attack_hurts_after_the_strike_delay(self):
        self.put_player_beside_cyclops()
        self.assertTrue(self.world.attack(self.player, self.cyclops.id, self.now))
        self.assertEqual(self.cyclops.hp, CYCLOPS.max_hp)
        self.run_time(PLAYER.strike_delay + 0.05)
        lost = CYCLOPS.max_hp - self.cyclops.hp
        self.assertTrue(PLAYER.damage[0] <= lost <= PLAYER.damage[1])

    def test_cannot_attack_too_often_or_from_afar(self):
        self.assertFalse(self.world.attack(self.player, self.cyclops.id, self.now))
        self.put_player_beside_cyclops()
        self.assertTrue(self.world.attack(self.player, self.cyclops.id, self.now))
        self.assertFalse(self.world.attack(self.player, self.cyclops.id, self.now + 0.3))
        self.assertTrue(self.world.attack(self.player, self.cyclops.id, self.now + PLAYER.attack_pause))

    def test_attacking_early_again_and_again_does_not_make_anyone_faster(self):
        self.put_player_beside_cyclops()
        start, attacks = self.now, 0
        while self.now < start + 10 * PLAYER.attack_pause:
            attacks += self.world.attack(self.player, self.cyclops.id, self.now)
            self.now += 0.01
        self.assertLessEqual(attacks, 11)

    def test_players_cannot_hurt_each_other(self):
        other = self.world.add_player(Profile("Testas"))
        self.assertFalse(self.world.attack(self.player, other.id, self.now))

    def test_stepping_away_avoids_the_hit(self):
        self.put_player_beside_cyclops()
        self.world.attack(self.cyclops, self.player.id, self.now)
        self.world.move(self.player, "right")
        self.run_time(CYCLOPS.strike_delay + 0.05)
        self.assertEqual(self.player.hp, PLAYER.max_hp)

    def test_dead_units_do_nothing_and_come_back(self):
        self.put_player_beside_cyclops()
        self.world.set_hp(self.player, 1)
        self.world.attack(self.cyclops, self.player.id, self.now)
        self.run_time(CYCLOPS.strike_delay + 0.05)
        self.assertFalse(self.player.is_alive)
        self.assertFalse(self.world.move(self.player, "down"))
        self.assertFalse(self.world.attack(self.player, self.cyclops.id, self.now + 1))
        self.run_time(self.player.respawn_time + 0.1)
        self.assertEqual(self.player.hp, PLAYER.max_hp)
        self.assertEqual(self.player.position, self.player.home)

    def test_wounds_heal_after_a_rest(self):
        self.world.set_hp(self.player, 50)
        self.player.next_heal_at = self.now + 5
        self.run_time(4.5)
        self.assertEqual(self.player.hp, 50)
        self.run_time(20)
        self.assertEqual(self.player.hp, PLAYER.max_hp)

    def test_cyclops_chases_and_hits_a_close_player(self):
        x, y = self.cyclops.position
        self.player.position = (x + 4, y)
        self.world.take_events()
        self.run_time(5, enemy_thinks=True)
        events = self.world.take_events()
        self.assertTrue(any(isinstance(e, AttackEvent) for e in events))
        self.assertTrue(any(isinstance(e, HpEvent) and e.id == self.player.id for e in events))

    def test_nobody_fights_with_empty_hands(self):
        self.cyclops.came_for.clear()
        self.player.quest = Quest()
        self.put_player_beside_cyclops()
        self.assertFalse(self.world.attack(self.player, self.cyclops.id, self.now))
        self.world.take_events()
        self.run_time(5, enemy_thinks=True)
        self.assertFalse(any(isinstance(e, AttackEvent) for e in self.world.take_events()))

    def test_cyclops_returns_home_when_the_player_runs_far(self):
        x, y = self.cyclops.position
        self.player.position = (x + 4, y)
        self.run_time(1, enemy_thinks=True)
        self.player.position = (39, 39)
        self.world.set_hp(self.cyclops, 30)
        self.run_time(20, enemy_thinks=True)
        self.assertLessEqual(distance(self.cyclops.position, CYCLOPS_HOME), 3)
        self.assertLess(self.cyclops.hp, CYCLOPS.max_hp)  # wounds heal slowly
        self.run_time(CYCLOPS.max_hp, enemy_thinks=True)
        self.assertEqual(self.cyclops.hp, CYCLOPS.max_hp)

    def test_he_strikes_back_also_on_the_way_home(self):
        self.cyclops.position = (CYCLOPS_HOME[0] + 7, CYCLOPS_HOME[1])
        self.enemy.is_going_home = True
        self.put_player_beside_cyclops()
        self.run_time(1, enemy_thinks=True)
        self.assertLess(self.player.hp, self.player.stats.max_hp)
        self.player.position = (39, 39)
        self.run_time(8, enemy_thinks=True)
        self.assertLessEqual(distance(self.cyclops.position, CYCLOPS_HOME), 3)


class SafePlacesTest(unittest.TestCase):
    def test_the_cyclops_does_not_follow_to_the_beach_or_to_aithra(self):
        farthest = GIVES_UP_AT + 1.5 + CYCLOPS.reach  # one more diagonal step and a blow
        for tile in (SPAWN_TILE, AITHRA_TILE):
            self.assertGreater(distance(tile, CYCLOPS_HOME), farthest)


if __name__ == "__main__":
    unittest.main()

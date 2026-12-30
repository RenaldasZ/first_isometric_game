import random
import unittest

from client.core.beast_unit import BeastUnit
from client.core.state import GameState
from client.core.unit import PUSH_TIME
from server.boar import Boar
from server.enemy import add_cyclops
from server.messages import PushEvent
from server.world import Strike, Unit, World
from shared.profile import Profile
from shared.quests import Quest
from shared.skills import WAVE, WAVE_SLOT, skill_of
from shared.units import KNOCK_TIME, distance

PLACE = (20, 20)
SKILLED = Quest("returned", place="island", has_met_heracles=True, lesson="learned", ring="heard")


class WaveTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(5)
        self.world = World()
        self.player = self.add_player(SKILLED)
        self.now = 100.0

    def add_player(self, quest):
        player = self.world.add_player(Profile("Testas"), quest=quest)
        player.position = PLACE
        return player

    def add_enemy(self, x, y, kind="boar"):
        enemy = self.world.add(Unit(kind, home=(x, y), respawn_time=1e9))
        enemy.hp = 10 ** 6
        return enemy

    def run_time(self, seconds, think=lambda now: None) -> None:
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            think(self.now)

    def call(self, player=None) -> bool:
        return self.world.use_skill(player or self.player, WAVE_SLOT, (1, 0), self.now)

    def test_only_poseidon_teaches_it(self) -> None:
        for ring, knows in (("none", False), ("given", False), ("heard", True), ("returned", True)):
            quest = Quest("returned", place="island", has_met_heracles=True, lesson="learned", ring=ring)
            self.assertEqual(self.call(self.add_player(quest)), knows, ring)
            self.assertEqual(quest.known_skills, (0, 1, 2) if knows else (0, 1))

    def test_it_works_with_every_weapon_but_not_with_a_pitchfork(self) -> None:
        for weapon in ("trident", "axe", "swords"):
            self.assertIs(skill_of(weapon, WAVE_SLOT), WAVE)
        self.assertIsNone(skill_of("pitchfork", WAVE_SLOT))

    def test_it_throws_boars_to_all_sides(self) -> None:
        boars = {way: self.add_enemy(PLACE[0] + way[0], PLACE[1] + way[1]) for way in ((1, 0), (-1, 0), (0, 1), (0, -1))}
        self.assertTrue(self.call())
        self.run_time(1)
        for (x, y), boar in boars.items():
            self.assertEqual(boar.position, (PLACE[0] + 4 * x, PLACE[1] + 4 * y))
            self.assertLess(boar.hp, 10 ** 6)

    def test_heavy_ones_go_less_far(self) -> None:
        cyclops = self.add_enemy(PLACE[0] + 2, PLACE[1], "cyclops")
        self.call()
        self.run_time(1)
        self.assertEqual(cyclops.position, (PLACE[0] + 3, PLACE[1]))

    def test_polyphemus_only_feels_it(self) -> None:
        polyphemus = self.add_enemy(PLACE[0] + 2, PLACE[1], "polyphemus")
        self.call()
        self.run_time(1)
        self.assertEqual(polyphemus.position, (PLACE[0] + 2, PLACE[1]))
        self.assertLess(polyphemus.hp, 10 ** 6)
        self.assertLess(polyphemus.knocked_until, self.now)

    def test_nobody_goes_through_a_tree_or_into_somebody(self) -> None:
        wall = frozenset((PLACE[0] + 3, y) for y in range(40))
        self.world.place = type("Place", (), {
            "is_free": lambda _, tile: tile not in wall and self.free(tile), "blocked": wall, "name": self.world.place.name,
        })()
        first, second = self.add_enemy(PLACE[0] + 1, PLACE[1]), self.add_enemy(PLACE[0] + 2, PLACE[1])
        self.call()
        self.run_time(1)
        self.assertLess(first.position[0], PLACE[0] + 3)
        self.assertLess(second.position[0], PLACE[0] + 3)
        self.assertNotEqual(first.position, second.position)

    @staticmethod
    def free(tile) -> bool:
        return 0 <= tile[0] < 40 and 0 <= tile[1] < 40

    def test_other_players_do_not_feel_it(self) -> None:
        friend = self.add_player(SKILLED)
        self.call()
        self.run_time(1)
        self.assertEqual((friend.position, friend.hp), (PLACE, friend.stats.max_hp))

    def test_it_stops_a_blow_that_has_begun(self) -> None:
        cyclops = self.add_enemy(PLACE[0] + 1, PLACE[1], "cyclops")
        self.call()
        self.run_time(WAVE.hits_at[0] - 0.1)
        cyclops.strike = Strike(self.now + 0.3, self.player.id)
        self.run_time(1)
        self.assertEqual(self.player.hp, self.player.stats.max_hp)

    def test_a_charge_ends_and_the_boar_needs_time(self) -> None:
        boar = Boar(self.world, self.add_enemy(PLACE[0] + 4, PLACE[1]))
        self.assertTrue(self.call())
        self.run_time(WAVE.hits_at[0] - 0.1)
        boar.start_charge((PLACE[0] - 3, PLACE[1]), self.now + 0.4)
        self.run_time(0.3, boar.think)
        self.assertIsNone(boar.charge)
        place = boar.unit.position
        self.run_time(KNOCK_TIME - 0.4, boar.think)
        self.assertEqual(boar.unit.position, place)
        self.assertEqual(self.player.hp, self.player.stats.max_hp)

    def test_a_real_cyclops_waits_after_it(self) -> None:
        enemy = add_cyclops(self.world, (PLACE[0] + 2, PLACE[1]))
        self.call()
        self.run_time(WAVE.hits_at[0] + 0.1, lambda now: None)
        place, hp = enemy.unit.position, self.player.hp
        self.run_time(KNOCK_TIME - 0.3, enemy.think)
        self.assertEqual((enemy.unit.position, self.player.hp), (place, hp))

    def test_it_has_its_own_long_pause(self) -> None:
        self.assertTrue(self.call())
        self.run_time(WAVE.time + 0.1)
        self.assertFalse(self.call())
        self.assertTrue(self.world.use_skill(self.player, 0, (1, 0), self.now))
        self.run_time(WAVE.pause)
        self.assertTrue(self.call())

    def test_everyone_sees_it_and_who_was_thrown(self) -> None:
        boar = self.add_enemy(PLACE[0] + 1, PLACE[1])
        self.world.take_events()
        self.call()
        self.run_time(1)
        self.assertIn(PushEvent(id=boar.id, position=(PLACE[0] + 4, PLACE[1])), self.world.take_events())


class SeenWaveTest(unittest.TestCase):
    def test_a_thrown_boar_slides_and_forgets_its_charge(self) -> None:
        state = GameState()
        boar = BeastUnit((5, 5), kind="boar")
        state.units["b"] = boar
        boar.line = ((5, 5), (1, 5))
        state.apply_message({"type": "push", "id": "b", "position": [8, 5]})
        self.assertIsNone(boar.line)
        seen = []
        for _ in range(12):
            boar.update(PUSH_TIME / 10)
            seen.append(boar.position[0])
        self.assertEqual(seen, sorted(seen))
        self.assertGreater(seen[2] - 5, 8 - seen[2])  # quickly at first
        self.assertEqual(boar.position, (8, 5))
        self.assertEqual((boar.tile, boar.pushes_made), ((8, 5), 1))
        self.assertLess(distance(boar.position, boar.tile), 0.01)


if __name__ == "__main__":
    unittest.main()

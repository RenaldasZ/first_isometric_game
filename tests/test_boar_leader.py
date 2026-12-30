import random
import unittest
from math import inf

from client.core.beast_unit import BeastUnit
from client.core.state import GameState
from client.core.unit import Unit as SeenUnit
from server.boar_leader import BoarLeader
from server.herd import (
    FEAR, HELPERS, HERD_SIZE, HOMES, LEADER_BODY_TIME, LEADER_COMES_FROM, LEADER_HOME, LEADER_TIME, OUT_OF_SIGHT, Herd,
)
from server.messages import CallEvent, ChargeEvent, DazeEvent, GoreEvent, ScrapeEvent, SpawnEvent
from server.world import Unit, World
from shared.levels import LEADER_XP, xp_for
from shared.pathfinding import find_path
from shared.profile import Profile
from shared.quests import Quest
from shared.units import CHARGING, LEADER_HP_FOR_EACH_HELPER, STATS, distance
from shared.world import AITHRA_TILE, FREE_TILES, SPAWN_TILE

FULL_HP = STATS["boar_leader"].max_hp


class LeaderFightTest(unittest.TestCase):
    """Only the leader, without other boars."""

    def setUp(self) -> None:
        random.seed(5)
        self.world = World()
        self.unit = self.world.add(Unit("boar_leader", home=LEADER_HOME, respawn_time=inf))
        self.leader = BoarLeader(self.world, self.unit)
        self.player = self.add_player("Jonas")
        self.now = 100.0
        self.world.take_events()

    def add_player(self, name):
        player = self.world.add_player(Profile(name), quest=Quest("gifted"), xp=xp_for(4))
        player.position = (LEADER_HOME[0] + 2, LEADER_HOME[1])
        return player

    def run_time(self, seconds, dodges=False):
        """Returns the events. dodges: the player always steps out of the way in time."""
        events = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.leader.think(self.now)
            new = self.world.take_events()
            events += new
            if dodges and any(isinstance(event, ChargeEvent) for event in new):
                self.player.position = self.safe_place()
        return events

    def safe_place(self):
        seen = BeastUnit(self.unit.position, kind="boar_leader")
        seen.charge(self.leader.charge.end)
        x, y = self.player.position
        near = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        return next(tile for tile in near if tile in FREE_TILES and not seen.threatens(tile))

    def wound(self, damage, player=None):
        self.world._wound(self.unit, player or self.player, damage, self.now)

    def test_he_does_not_start_a_fight(self) -> None:
        events = self.run_time(40)
        self.assertFalse([e for e in events if isinstance(e, (ScrapeEvent, ChargeEvent))])

    def test_dizzy_only_after_the_third_charge(self) -> None:
        self.wound(1)
        events = self.run_time(40, dodges=True)
        kinds = [type(e) for e in events if isinstance(e, (ChargeEvent, DazeEvent, GoreEvent))]
        self.assertEqual(kinds[:8], [*[ChargeEvent] * 3, DazeEvent] * 2)
        self.assertNotIn(GoreEvent, kinds)
        self.assertEqual(self.player.hp, self.player.stats.max_hp)

    def test_a_hit_hurts_more_than_of_a_usual_boar(self) -> None:
        self.wound(1)
        while self.player.hp == self.player.stats.max_hp:
            self.run_time(0.05)
        self.assertGreater(self.player.stats.max_hp - self.player.hp, STATS["boar"].damage[1])
        self.assertGreaterEqual(distance(self.unit.position, self.player.position), 1.5)

    def test_standing_right_on_him_is_not_safe(self) -> None:
        self.wound(1)
        self.player.position = self.unit.position
        self.run_time(6)
        self.assertLess(self.player.hp, self.player.stats.max_hp)

    def test_neither_is_going_after_him_when_he_backs_off(self) -> None:
        self.wound(1)
        wounds = 0
        for _ in range(100):
            if not self.leader.charge:
                self.player.position = self.unit.position
            wounds += sum(isinstance(event, GoreEvent) for event in self.run_time(0.2))
            self.player.hp = self.player.stats.max_hp
        self.assertGreater(wounds, 3)

    def test_he_calls_once_in_a_fight(self) -> None:
        self.wound(FULL_HP // 2 - 1)
        self.assertFalse([e for e in self.run_time(10, dodges=True) if isinstance(e, CallEvent)])
        self.wound(1)
        self.assertEqual(sum(isinstance(e, CallEvent) for e in self.run_time(30, dodges=True)), 1)
        self.assertTrue(self.leader.is_calling)

    def test_his_wounds_do_not_heal_in_a_fight(self) -> None:
        self.wound(100)
        self.run_time(20, dodges=True)
        self.assertEqual(self.unit.hp, FULL_HP - 100)
        self.player.position = SPAWN_TILE
        self.run_time(60)
        self.assertEqual(self.unit.hp, FULL_HP)
        self.assertFalse(self.leader.is_angry)

    def test_he_fights_up_to_the_shore(self) -> None:
        self.wound(1)
        self.player.position = (0, 30)
        self.run_time(4)
        self.assertTrue(self.unit.hit_by and self.leader.is_angry)

    def test_he_is_stronger_against_two(self) -> None:
        friend = self.add_player("Ona")
        self.wound(FULL_HP // 4)
        self.run_time(1)
        self.assertEqual(self.unit.stats.max_hp, FULL_HP)
        self.wound(1, friend)
        self.run_time(8, dodges=True)
        self.assertEqual(self.unit.stats.max_hp, FULL_HP + LEADER_HP_FOR_EACH_HELPER)
        self.assertAlmostEqual(self.unit.hp / self.unit.stats.max_hp, 0.75, delta=0.01)
        self.player.position = friend.position = SPAWN_TILE
        self.run_time(20)
        self.assertEqual(self.unit.stats.max_hp, FULL_HP)
        self.assertLessEqual(self.unit.hp, FULL_HP)


class LeaderInHerdTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(3)
        self.world = World()
        self.herd = Herd(self.world)
        self.now = 100.0

    def add_player(self, stage="gifted", name="Jonas"):
        return self.world.add_player(Profile(name), quest=Quest(stage), xp=xp_for(4))

    def run_time(self, seconds):
        winners = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            winners += self.herd.think(self.now)
        return winners

    def come(self, *names):
        players = [self.add_player(name=name) for name in names or ("Jonas",)]
        self.run_time(LEADER_TIME + 25)
        return players

    def wound(self, player, damage):
        self.world._wound(self.herd.leader.unit, player, damage, self.now)

    def test_his_places_are_good(self) -> None:
        for tile in (LEADER_HOME, *LEADER_COMES_FROM):
            self.assertIn(tile, FREE_TILES)
            self.assertTrue(find_path(SPAWN_TILE, tile))
        # Whoever has just talked to Aithra does not see how he appears.
        self.assertGreater(distance(LEADER_COMES_FROM[0], AITHRA_TILE), OUT_OF_SIGHT + 2)
        self.assertGreaterEqual(sum(distance(home, LEADER_HOME) >= FEAR for home in HOMES), HERD_SIZE)

    def test_he_comes_only_for_the_gift(self) -> None:
        for stage in ("growing", "lifted", "proved", "warned", "returned"):
            player = self.add_player(stage)
            self.run_time(LEADER_TIME + 1)
            self.assertIsNone(self.herd.leader, stage)
            self.world.remove(player.id)
        self.world.take_events()
        self.add_player()
        self.run_time(LEADER_TIME + 1)
        spawned = [e for e in self.world.take_events() if isinstance(e, SpawnEvent) and e.kind == "boar_leader"]
        self.assertEqual([e.position for e in spawned], [LEADER_COMES_FROM[0]])
        self.run_time(25)
        self.assertLessEqual(distance(self.herd.leader.unit.position, LEADER_HOME), 2.5)

    def test_other_boars_keep_away(self) -> None:
        self.come()
        self.run_time(60)
        self.assertEqual(len(self.herd.boars), HERD_SIZE)
        for boar in self.herd.boars:
            self.assertGreaterEqual(distance(boar.unit.home, LEADER_HOME), FEAR)
            self.assertLessEqual(distance(boar.unit.position, boar.unit.home), 2.5)

    def test_two_boars_help_and_run_away_without_him(self) -> None:
        player, = self.come()
        player.position = (LEADER_HOME[0] + 3, LEADER_HOME[1])
        self.wound(player, FULL_HP // 2 + 1)
        self.run_time(3)
        helpers = [boar for boar in self.herd.boars if boar.leader]
        self.assertEqual(len(helpers), HELPERS)
        for _ in range(24):
            player.hp = player.stats.max_hp  # does not fall
            self.run_time(0.5)
        self.assertTrue(all(distance(boar.unit.position, player.position) < 9 for boar in helpers))
        self.wound(player, FULL_HP)
        self.run_time(40)
        for boar in helpers:
            self.assertFalse(boar.is_angry or boar.leader or boar.unit.hit_by)
            self.assertLessEqual(distance(boar.unit.position, boar.unit.home), 2.5)

    def test_somebody_helps_even_if_all_are_beaten(self) -> None:
        player, = self.come()
        for boar in self.herd.boars:
            self.world._wound(boar.unit, player, boar.unit.hp, self.now)
        self.run_time(0.1)
        player.position = (LEADER_HOME[0] + 3, LEADER_HOME[1])
        self.wound(player, FULL_HP // 2 + 1)
        self.run_time(3)
        self.assertEqual(sum(boar.leader is not None for boar in self.herd.boars), HELPERS)
        self.assertEqual(len(self.herd.boars) + len(self.herd.missing), HERD_SIZE)

    def test_reward(self) -> None:
        jonas, ona = self.come("Jonas", "Ona")
        petras, guest = self.add_player(name="Petras"), self.add_player("growing", "Svečias")
        before = jonas.xp
        self.wound(jonas, 200)
        self.wound(ona, 100)
        self.wound(guest, FULL_HP)
        winners = self.run_time(0.1)
        self.assertCountEqual(winners, [jonas, ona, guest])
        self.assertEqual([p.quest.stage for p in (jonas, ona, guest, petras)], ["proved", "proved", "growing", "gifted"])
        self.assertEqual([p.xp - before for p in (jonas, ona, guest, petras)], [LEADER_XP] * 3 + [0])
        beaten = self.herd.leader.unit
        self.run_time(LEADER_BODY_TIME - 1)
        self.assertIs(self.herd.leader.unit, beaten)
        self.run_time(LEADER_TIME + 3)  # another one comes for the one who did not fight
        self.assertTrue(self.herd.leader.unit.is_alive)
        self.assertNotIn(beaten.id, self.world.units)

    def test_aithra_hears_about_the_collar(self) -> None:
        quest = Quest("proved")
        self.assertFalse(quest.gets_more_food)  # the news first
        self.assertEqual(quest.after_talk(), Quest("warned"))
        self.assertEqual(Quest("warned").after_talk(), Quest("warned", has_food=True))
        for stage in ("proved", "warned", "returned"):
            self.assertTrue(Quest(stage).has_gift and Quest(stage).meets_boars and Quest(stage).can_call_cyclops)

    def test_he_leaves_when_nobody_is_here(self) -> None:
        player, = self.come()
        self.world.remove(player.id)
        self.run_time(1)
        self.assertFalse(self.world.units)


class SeenLeaderTest(unittest.TestCase):
    """What the client shows."""

    def setUp(self) -> None:
        self.state = GameState()
        self.state.client_id = "me"
        self.state.units = {"me": SeenUnit((13, 30))}
        self.tell("spawn", kind="boar_leader", position=[15, 31], direction="down", hp=FULL_HP, max_hp=FULL_HP)
        self.leader = self.state.units["b"]

    def tell(self, message_type, **more) -> None:
        self.state.apply_message({"type": message_type, "id": "b", **more})

    def test_his_charge_is_wider(self) -> None:
        self.assertIsInstance(self.leader, BeastUnit)
        self.tell("charge", end=(9, 31))
        self.assertTrue(self.leader.threatens((13, 31)))
        self.assertFalse(self.leader.threatens((13, 32)))
        self.assertGreater(CHARGING["boar_leader"].half_width, CHARGING["boar"].half_width)

    def test_long_bar_only_when_he_is_wounded(self) -> None:
        self.assertIsNone(self.state.strong_foe)
        self.tell("hp", hp=FULL_HP - 10)
        self.assertIs(self.state.strong_foe, self.leader)
        self.assertIsNone(self.state.foe)  # no storm for him
        self.state.player.position = (13, 5)
        self.assertIsNone(self.state.strong_foe)

    def test_new_strength_is_not_a_wound(self) -> None:
        self.tell("hp", hp=400)
        self.tell("strength", hp=630, max_hp=820)
        self.assertEqual((self.leader.hp, self.leader.stats.max_hp, self.leader.added_hp), (630, 820, 230))
        self.tell("call")
        self.assertEqual(self.leader.calls_made, 1)


if __name__ == "__main__":
    unittest.main()

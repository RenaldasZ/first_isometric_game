import json
import random
import unittest
from dataclasses import asdict, replace
from math import atan2, degrees

from client.core.beast_unit import BeastUnit
from client.core.state import GameState
from client.story.tasks import task_text
from server.messages import AttackEvent, ChargeEvent, GoreEvent, HuntEvent, ScrapeEvent
from server.pack import BODY_TIME, GIVES_UP_AT, HOMES, OUT_OF_SIGHT, RETURN_TIME, RING, SEES_AT, Pack
from server.storage import _read_quest
from server.world import World
from shared.forest import FOREST_SPAWN, HERACLES_TILE, WOLF_DEN
from shared.levels import WOLF_XP, xp_for
from shared.pathfinding import find_path
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import Quest
from shared.units import STATS, distance

READY = Quest("returned", place="forest", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="hunting")


class PackTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(3)
        self.world = World(FOREST)
        self.pack = Pack(self.world)
        self.now = 100.0
        self.player = self.add_player("Jonas")

    def add_player(self, name, quest=READY):
        return self.world.add_player(Profile(name), quest=quest, xp=xp_for(5))

    def run_time(self, seconds, dodges=False, each_tick=None):
        """Returns the events. dodges: the player always steps out of the way in time."""
        events = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.pack.think(self.now)
            new = self.world.take_events()
            events += [(self.now, event) for event in new]
            if dodges:
                for event in new:
                    if isinstance(event, ChargeEvent):
                        self.step_aside(event)
            if each_tick:
                each_tick()
        return events

    def step_aside(self, event):
        seen = BeastUnit(self.world.units[event.id].position, kind="wolf")
        seen.charge(event.end)
        x, y = self.player.position
        near = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        self.player.position = next(t for t in near if FOREST.is_free(t) and not seen.threatens(t))

    def start_fight(self):
        self.run_time(1)
        self.player.position = WOLF_DEN
        self.world.take_events()

    def beat(self, wolf, player=None):
        self.world._wound(wolf.unit, player or self.player, 1000, self.now)

    @staticmethod
    def of(kind, events):
        return [event for _, event in events if isinstance(event, kind)]

    def test_they_live_far_from_heracles_and_everyone_can_come_there(self) -> None:
        self.assertGreater(distance(WOLF_DEN, HERACLES_TILE), GIVES_UP_AT)
        for home in HOMES:
            self.assertTrue(FOREST.is_free(home))
            self.assertTrue(find_path(FOREST_SPAWN, home, FOREST.blocked))

    def test_they_come_only_for_those_whom_heracles_has_told_about_them(self) -> None:
        self.player.quest = Quest("returned", place="forest", has_met_heracles=True, lesson="learned")
        self.run_time(5)
        self.assertEqual(self.pack.wolves, [])
        self.player.quest = READY
        self.run_time(1)
        self.assertEqual(len(self.pack.wolves), 4)

    def test_nobody_is_attacked_from_far_away(self) -> None:
        self.run_time(1)
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        events = self.run_time(60)
        self.assertFalse(self.of(ScrapeEvent, events) + self.of(AttackEvent, events))

    def test_a_beginner_may_walk_by_until_he_hits_one(self) -> None:
        self.run_time(1)
        beginner = self.add_player("Ona", Quest("returned", place="forest"))
        beginner.position = WOLF_DEN
        self.assertFalse(self.of(HuntEvent, self.run_time(10)))
        self.world._wound(self.pack.wolves[0].unit, beginner, 5, self.now)
        self.run_time(0.1)
        self.assertEqual(set(self.pack.rings), {beginner.id})

    def test_all_of_them_come_and_surround_the_player(self) -> None:
        self.start_fight()
        self.run_time(2)
        x, y = self.player.position
        angles = sorted(degrees(atan2(w.unit.position[1] - y, w.unit.position[0] - x)) for w in self.pack.wolves)
        gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 360 - angles[-1]]
        self.assertLess(max(gaps), 150)
        for wolf in self.pack.wolves:
            self.assertAlmostEqual(distance(wolf.unit.position, self.player.position), RING, delta=1.2)

    def test_only_one_attacks_at_a_time_and_not_always_the_same(self) -> None:
        self.start_fight()
        attackers = []

        def look():
            self.player.hp = self.player.stats.max_hp
            busy = [w for w in self.pack.wolves if w.charge or w.growls_at or w.unit.strike]
            self.assertLessEqual(len(busy), 1)
            attackers.extend(w for w in busy if not attackers or attackers[-1] is not w)

        self.run_time(60, each_tick=look)
        self.assertGreater(len(attackers), 12)
        self.assertEqual(len(set(map(id, attackers))), 4)

    def test_whoever_steps_aside_in_time_is_not_hurt_by_leaps(self) -> None:
        self.start_fight()
        events = self.run_time(60, dodges=True)
        self.assertGreater(len(self.of(ChargeEvent, events)), 8)
        self.assertFalse(self.of(GoreEvent, events))

    def test_whoever_stands_still_gets_hurt(self) -> None:
        self.start_fight()
        self.run_time(12)
        self.assertLess(self.player.hp, self.player.stats.max_hp)

    def test_a_wound_stops_the_leap(self) -> None:
        self.start_fight()
        while not any(wolf.growls_at for wolf in self.pack.wolves):
            self.run_time(0.05)
        wolf = next(wolf for wolf in self.pack.wolves if wolf.growls_at)
        self.world._wound(wolf.unit, self.player, 5, self.now)
        events = self.run_time(1)
        self.assertNotIn(wolf.unit.id, [event.id for event in self.of(ChargeEvent, events)])

    def test_they_attack_those_who_run_and_then_give_up(self) -> None:
        self.start_fight()
        self.run_time(1)
        path = find_path(self.player.position, FOREST_SPAWN, FOREST.blocked)
        events = []
        for direction in path:
            self.world.move(self.player, direction)
            events += self.run_time(0.3)
        self.assertTrue(self.of(ScrapeEvent, events))
        self.assertFalse(self.pack.rings)
        self.assertTrue(all(not wolf.unit.came_for for wolf in self.pack.wolves))
        self.run_time(15)
        for wolf in self.pack.wolves:
            self.assertLess(distance(wolf.unit.position, wolf.unit.home), 3)
            self.assertEqual(wolf.unit.hp, STATS["wolf"].max_hp)

    def test_two_players_share_the_wolves(self) -> None:
        self.start_fight()
        other = self.add_player("Ona")
        other.position = (WOLF_DEN[0] - 3, WOLF_DEN[1])
        self.run_time(1)
        self.assertEqual([len(ring.wolves) for ring in self.pack.rings.values()], [2, 2])
        other.hp = 0
        self.run_time(0.1)
        self.assertEqual([len(ring.wolves) for ring in self.pack.rings.values()], [4])

    def test_reward_and_the_next_pack(self) -> None:
        self.start_fight()
        self.run_time(1)
        before = self.player.xp
        for wolf in list(self.pack.wolves):
            self.beat(wolf)
        self.run_time(0.1)
        self.assertEqual(self.player.xp, before + 4 * WOLF_XP)
        self.assertFalse(self.pack.wolves or self.pack.rings)
        self.player.quest = replace(self.player.quest, lycaon="beaten")  # test_lycaon.py is about him
        self.run_time(BODY_TIME)
        self.assertEqual([unit.kind for unit in self.world.units.values()], ["player"])
        self.run_time(RETURN_TIME)
        self.assertFalse(self.pack.wolves)  # not before the player's eyes
        self.player.position = FOREST_SPAWN
        self.run_time(0.1)
        self.assertEqual(len(self.pack.wolves), 4)

    def test_the_task_from_the_first_talk_to_the_last(self) -> None:
        self.player.quest = Quest("returned", place="forest", has_met_heracles=True, lesson="learned")
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        self.assertIn("Herakliu", task_text(self.player.quest, 5, False, False))
        self.assertTrue(self.world.talk(self.player))
        self.assertFalse(self.world.talk(self.player))  # nothing new to tell yet
        self.run_time(0.1)
        self.start_fight()
        self.run_time(1)
        for beaten, wolf in enumerate(list(self.pack.wolves), start=1):
            self.beat(wolf)
            self.run_time(0.1)
            self.assertEqual(self.player.quest.wolves_beaten, beaten)
        self.assertEqual(self.player.quest.wolf_hunt, "beaten")
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest.wolf_hunt, "told")
        self.assertNotIn("Likaon", task_text(self.player.quest, 5, False, False))  # he is a surprise

    def test_wolves_beaten_together_count_for_everyone_who_was_sent(self) -> None:
        self.start_fight()
        friend = self.add_player("Ona")
        helper = self.add_player("Petras", Quest("returned", place="forest"))
        wolf, other = self.pack.wolves[:2]
        for player in (self.player, friend, helper):
            self.world._wound(wolf.unit, player, 20, self.now)
        self.beat(wolf)
        self.beat(other)
        self.run_time(0.1)
        self.assertEqual([p.quest.wolves_beaten for p in (self.player, friend, helper)], [2, 1, 0])

    def test_the_client_and_the_save_file_know_the_task(self) -> None:
        quest = Quest("returned", place="forest", lesson="learned", wolf_hunt="hunting", wolves_beaten=2, lycaon="met")
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(quest)))), quest)
        self.assertEqual(_read_quest(json.dumps(asdict(quest))), quest)
        self.assertIn("2 / 4", task_text(replace(quest, lycaon="none"), 5, False, False))

    def test_they_see_less_far_than_they_hide(self) -> None:
        self.assertLess(SEES_AT, OUT_OF_SIGHT)


if __name__ == "__main__":
    unittest.main()

import random
import unittest
from dataclasses import replace

from client.core.beast_unit import BeastUnit
from client.story.tasks import task_text
from server.lycaon import BODY_TIME, COMES_AFTER, COMES_FROM, GUARDS, HOWL_TIME, OUT_OF_SIGHT
from server.messages import AttackEvent, CallEvent, ChargeEvent, GoreEvent, SlamEvent
from server.pack import RETURN_TIME, Pack
from server.world import World
from shared.forest import FOREST_SPAWN, HERACLES_TILE, WOLF_DEN
from shared.levels import LYCAON_XP, xp_for
from shared.pathfinding import find_path
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import Quest
from shared.units import LYCAON_HP_FOR_EACH_HELPER, SLAM_REACH, STATS, distance

HUNTING = Quest("returned", place="forest", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="hunting")
WAITING = replace(HUNTING, wolf_hunt="beaten", wolves_beaten=4)


class LycaonTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(5)
        self.world = World(FOREST)
        self.pack = Pack(self.world)
        self.now = 100.0
        self.player = self.add_player("Jonas", WAITING)
        self.player.position = WOLF_DEN

    def add_player(self, name, quest):
        return self.world.add_player(Profile(name), quest=quest, xp=xp_for(5))

    @property
    def lycaon(self):
        return self.pack.lair.lycaon

    def run_time(self, seconds, each_event=None, each_tick=None):
        events = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.pack.think(self.now)
            new = self.world.take_events()
            events += new
            for event in new if each_event else ():
                each_event(event)
            if each_tick:
                each_tick()
        return events

    def keep_alive(self):
        self.player.hp = self.player.stats.max_hp

    def meet(self):
        self.run_time(COMES_AFTER + 0.2)
        self.assertIsNotNone(self.lycaon)

    def beat(self, *players):
        for player in players or (self.player,):
            self.world._wound(self.lycaon.unit, player, self.lycaon.unit.hp // 2 + 1, self.now)
        self.world._wound(self.lycaon.unit, self.player, 5000, self.now)
        self.run_time(0.1)

    @staticmethod
    def of(kind, events):
        return [event for event in events if isinstance(event, kind)]

    def test_he_can_walk_from_every_edge_to_the_den(self) -> None:
        for tile in COMES_FROM:
            self.assertTrue(FOREST.is_free(tile))
            self.assertTrue(find_path(tile, WOLF_DEN, FOREST.blocked))
        self.assertGreater(distance(WOLF_DEN, HERACLES_TILE), GUARDS)

    def test_he_comes_only_after_the_whole_pack(self) -> None:
        self.player.quest = HUNTING
        self.player.position = FOREST_SPAWN
        self.run_time(1)
        self.player.position = WOLF_DEN
        for wolf in list(self.pack.wolves):
            self.run_time(COMES_AFTER + 1, each_tick=self.keep_alive)
            self.assertIsNone(self.lycaon)
            self.world._wound(wolf.unit, self.player, 1000, self.now)
        self.run_time(COMES_AFTER - 0.5)
        self.assertIsNone(self.lycaon)
        events = self.run_time(1)
        self.assertEqual(len(self.of(CallEvent, events)), 1)
        self.assertGreaterEqual(distance(self.lycaon.unit.position, WOLF_DEN), OUT_OF_SIGHT)
        self.assertEqual(self.player.quest.lycaon, "met")
        self.assertIn("Likaon", task_text(self.player.quest, 5, False, False))

    def test_he_howls_first_and_then_comes_and_fights(self) -> None:
        self.meet()
        place = self.lycaon.unit.position
        self.run_time(HOWL_TIME - 0.5)
        self.assertEqual(self.lycaon.unit.position, place)
        events = self.run_time(100, each_tick=self.keep_alive)
        for kind in (SlamEvent, AttackEvent, ChargeEvent):
            self.assertGreaterEqual(len(self.of(kind, events)), 3, kind)

    def test_whoever_steps_aside_and_away_is_not_hurt(self) -> None:
        """By leaps and by the blow on the ground. A bite is quick, but it is weaker."""
        self.meet()
        hurt = []

        def dodge(event):
            (x, y), him = here, _ = self.player.position, self.lycaon.unit.position
            near = [(x + dx, y + dy) for dx in range(-5, 6) for dy in range(-5, 6)]
            free = [tile for tile in near if FOREST.is_free(tile)]
            if isinstance(event, ChargeEvent):
                seen = BeastUnit(him, kind="lycaon")
                seen.charge(event.end)
                safe = [tile for tile in free if not seen.threatens(tile)]
                self.player.position = min(safe, key=lambda tile: distance(tile, here))
                self.assertLess(distance(self.player.position, here), 2.3)
            elif isinstance(event, SlamEvent):
                safe = [tile for tile in free if distance(tile, him) > SLAM_REACH]
                self.player.position = min(safe, key=lambda tile: distance(tile, here))
                self.assertLess(distance(self.player.position, here), 4.5)  # there is time to run so far
            elif isinstance(event, GoreEvent):
                hurt.append(event)

        self.run_time(90, each_event=dodge, each_tick=self.keep_alive)
        self.assertFalse(hurt)

    def test_he_leaps_more_when_he_is_wounded(self) -> None:
        self.meet()
        self.run_time(HOWL_TIME + 6, each_tick=self.keep_alive)
        self.world._wound(self.lycaon.unit, self.player, STATS["lycaon"].max_hp // 2 + 1, self.now)
        self.run_time(60, each_tick=self.keep_alive)
        self.assertEqual(self.lycaon.charging.in_a_row, 3)

    def test_beaten_he_lies_there_until_nobody_sees_him(self) -> None:
        self.meet()
        before = self.player.xp
        self.beat()
        self.assertEqual(self.player.quest.lycaon, "beaten")
        self.assertEqual(self.player.xp, before + LYCAON_XP)
        self.assertIn("Herakl", task_text(self.player.quest, 5, False, False))
        self.player.position = min(self.lycaon.unit.position, WOLF_DEN)
        self.assertFalse(self.of(AttackEvent, self.run_time(BODY_TIME + 60)))
        self.assertIsNotNone(self.lycaon)
        self.player.position = FOREST_SPAWN
        self.run_time(0.1)
        self.assertIsNone(self.lycaon)
        self.run_time(RETURN_TIME)
        self.assertEqual(len(self.pack.wolves), 4)  # there is again somebody to fight with
        self.player.position = WOLF_DEN
        for wolf in list(self.pack.wolves):
            self.world._wound(wolf.unit, self.player, 1000, self.now)
        self.run_time(COMES_AFTER + 5)
        self.assertIsNone(self.lycaon)  # but he comes only once

    def test_heracles_wants_to_hear_about_him_once(self) -> None:
        self.meet()
        self.beat()
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest.lycaon, "told")
        self.assertFalse(self.player.quest.awaits_lycaon)
        self.assertEqual(task_text(self.player.quest, 5, False, False), "Apžiūrėk taką už nuvirtusio medžio")
        self.assertFalse(self.world.talk(self.player))

    def test_he_waits_for_whoever_ran_away_or_fell(self) -> None:
        self.meet()
        self.run_time(HOWL_TIME + 6, each_tick=self.keep_alive)
        self.player.position = HERACLES_TILE[0], HERACLES_TILE[1] + 1
        self.assertFalse(self.world.talk(self.player))  # there is nothing to tell yet
        self.run_time(20)
        self.assertFalse(self.lycaon.unit.came_for)
        self.assertLess(distance(self.lycaon.unit.position, WOLF_DEN), 3)
        self.assertFalse(self.pack.wolves)

    def test_he_comes_for_those_who_beat_the_wolves_before_he_was_made(self) -> None:
        self.player.quest = replace(WAITING, wolf_hunt="told")
        self.player.position = FOREST_SPAWN
        self.run_time(20)
        self.assertIsNone(self.lycaon)
        self.player.position = WOLF_DEN
        self.meet()

    def test_he_gives_place_to_the_wolves_when_somebody_else_needs_them(self) -> None:
        self.meet()
        self.player.position = FOREST_SPAWN
        self.run_time(30)
        self.assertIsNotNone(self.lycaon)
        friend = self.add_player("Ona", HUNTING)
        self.run_time(RETURN_TIME)
        self.assertIsNone(self.lycaon)
        self.assertEqual(len(self.pack.wolves), 4)
        friend.position = WOLF_DEN
        self.run_time(1)
        self.assertTrue(self.pack.rings)

    def test_helpers_make_him_stronger_but_only_those_who_were_sent_finish_the_task(self) -> None:
        self.meet()
        helper = self.add_player("Petras", Quest("returned", place="forest"))
        helper.position = WOLF_DEN
        self.run_time(HOWL_TIME + 5, each_tick=self.keep_alive)
        self.assertEqual(self.lycaon.unit.came_for, {self.player.id})
        self.world._wound(self.lycaon.unit, helper, 200, self.now)
        self.run_time(4, each_tick=self.keep_alive)
        self.assertEqual(self.lycaon.unit.stats.max_hp, STATS["lycaon"].max_hp + LYCAON_HP_FOR_EACH_HELPER)
        self.beat()
        self.assertEqual((self.player.quest.lycaon, helper.quest.lycaon), ("beaten", "none"))
        self.assertGreater(helper.xp, xp_for(5))


if __name__ == "__main__":
    unittest.main()

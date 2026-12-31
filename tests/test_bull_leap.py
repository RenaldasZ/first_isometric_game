"""The bull in the yard and the leap over it."""
import json
import random
import unittest
from dataclasses import asdict, replace

from client.core.bull_unit import BullUnit
from client.core.state import GameState
from client.core.unit import TOSSED_FOR
from client.scenes.bull_lesson import BullLesson
from server.bull import RUN_UP, Bull
from server.world import World
from shared.bull_leap import BULL_GROUND, FALLS_FOR, LATEST, SOONEST, STANDS_UP, Run, body_of_bull
from shared.bull_yard import ARIADNE_TILE, YARD_SPAWN
from shared.places import YARD
from shared.profile import Profile
from shared.quests import LEAPS, Quest, weapon_of
from shared.units import distance

TICK = 0.05
LEARNS = Quest(
    "returned", place="yard", has_met_heracles=True, lesson="learned", icarus="departed", knows_father=True, crete="told",
    has_met_minos=True, ring="returned", leap="told",
)
MIDDLE = (20, 20)


class RunTest(unittest.TestCase):
    def test_it_gains_speed_and_slows_down(self) -> None:
        for end in ((26, 20), (14, 27), (15, 21)):
            run = Run((26, 14) if end[0] < 20 else (14, 15), end)
            places = [run.done(i * 0.01) for i in range(round(run.lasts / 0.01) + 50)]
            self.assertEqual(places[0], 0)
            self.assertAlmostEqual(places[-1], run.length, places=2)
            steps = [b - a for a, b in zip(places, places[1:])]
            self.assertGreaterEqual(min(steps), -1e-9)
            self.assertLess(max(steps), 0.06)  # never jumps

    def test_it_knows_when_it_will_be_somewhere(self) -> None:
        run = Run((14, 14), (26, 27))
        for tiles in (0.5, 1.2, 1.3, 6, 12, run.length - 2, run.length - 0.3):
            self.assertAlmostEqual(run.done(run.reaches(tiles)), tiles, places=5)


class BullTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(3)
        self.yard = World(YARD)
        self.bull = Bull(self.yard)
        self.now = 100.0
        self.player = self.add_player("Ona", MIDDLE)
        self.state = GameState()
        self.state.apply_message({
            "type": "init", "client_id": self.player.id, "xp": 0, "quest": asdict(self.player.quest),
            "units": {i: json.loads(unit.info().model_dump_json()) for i, unit in self.yard.units.items()},
        })
        self.yard.take_events()

    def add_player(self, name, tile, quest=LEARNS):
        player = self.yard.add_player(Profile(name), quest=quest)
        player.position = tile
        return player

    def step(self) -> list[dict]:
        self.now += TICK
        self.yard.tick(self.now)
        self.bull.think(self.now)
        events = [json.loads(event.model_dump_json()) for event in self.yard.take_events()]
        for event in events:
            self.state.apply_message(event)
        for unit in self.state.units.values():
            unit.update(TICK)
        return events

    def run_until(self, is_enough, seconds=40) -> list[dict]:
        events = []
        for _ in range(round(seconds / TICK)):
            events += self.step()
            if is_enough():
                return events
        self.fail("it took too long")

    @property
    def meets_in(self) -> float:
        return self.bull.runs.meets_in(self.player.position, self.now - self.bull.starts_at)

    def wait_for(self, meets_in) -> None:
        self.run_until(lambda: self.bull.runs is not None)
        self.run_until(lambda: self.bull.runs is None or self.meets_in <= meets_in)

    # --- The leap ---

    def test_a_good_leap(self) -> None:
        for wanted in (LATEST - 0.02, 0.7, SOONEST + TICK):
            self.wait_for(wanted)
            before = self.player.position
            run = self.bull.runs
            self.bull.leap(self.player, self.now)
            self.assertGreater(distance(before, self.player.position), 2)
            self.assertLess(run.along(self.player.position), run.along(before))  # behind the bull
            self.run_until(lambda: self.bull.runs is None)
            self.assertEqual(self.player.hp, self.player.stats.max_hp)
            drawn = self.state.player
            self.assertEqual(drawn.position, self.player.position)
            self.assertFalse(drawn.is_leaping or drawn.is_down)
            self.player.position = MIDDLE
        self.assertEqual(self.player.quest.leaps, 3)
        self.assertTrue(self.player.quest.has_learned_leap)

    def test_the_drawn_player_is_over_the_drawn_bull(self) -> None:
        self.wait_for(0.7)
        self.bull.leap(self.player, self.now)
        drawn, bull = self.state.player, self.state.bull
        nearest = 99.0
        for _ in range(round((0.7 + FALLS_FOR + STANDS_UP) / TICK) + 2):
            self.step()
            if abs(drawn.last_leap.age - drawn.last_leap.meets_in) <= TICK:
                nearest = min(nearest, distance(drawn.position, bull.position))
        self.assertLess(nearest, 0.35)

    def test_the_leap_counts_when_they_land(self) -> None:
        self.wait_for(0.7)
        self.bull.leap(self.player, self.now)
        for _ in range(round((0.7 + FALLS_FOR) / TICK) - 2):
            self.step()
        self.assertEqual(self.player.quest.leaps, 0)
        self.run_until(lambda: self.player.quest.leaps == 1, 0.3)

    def test_who_leaves_in_the_air_has_not_landed(self) -> None:
        self.wait_for(0.7)
        self.bull.leap(self.player, self.now)
        del self.yard.units[self.player.id]
        self.run_until(lambda: not self.bull.landings)
        self.assertEqual(self.player.quest.leaps, 0)

    def test_too_early_and_only_one_try(self) -> None:
        self.run_until(lambda: self.bull.runs is not None)
        self.bull.leap(self.player, self.now)
        self.assertEqual([event.type for event in self.yard.events], ["hurry"])
        self.wait_for(0.7)
        self.bull.leap(self.player, self.now)
        self.run_until(lambda: self.bull.runs is None)
        self.assertLess(self.player.hp, self.player.stats.max_hp)
        self.assertEqual(self.player.quest.leaps, 0)

    def test_too_late(self) -> None:
        self.wait_for(SOONEST - 0.06)
        self.bull.leap(self.player, self.now)
        events = self.run_until(lambda: self.bull.runs is None)
        self.assertEqual(sum(event["type"] == "toss" for event in events), 1)

    def test_without_a_run_nothing_happens(self) -> None:
        self.bull.leap(self.player, self.now)
        self.assertFalse(self.yard.events)

    def test_who_steps_aside_is_safe(self) -> None:
        self.run_until(lambda: self.bull.runs is not None)
        way = self.bull.runs.way
        self.player.position = round(MIDDLE[0] - way[1] * 2), round(MIDDLE[1] + way[0] * 2)
        self.bull.leap(self.player, self.now)
        self.run_until(lambda: self.bull.runs is None)
        self.assertEqual(self.player.hp, self.player.stats.max_hp)

    def test_it_kills_nobody(self) -> None:
        self.player.hp = 3
        for _ in range(3):
            self.wait_for(0)
            self.run_until(lambda: self.bull.runs is None)
            self.player.position = MIDDLE
            self.player.hp = min(self.player.hp, 3)
        self.assertGreaterEqual(self.player.hp, 1)

    # --- Whom it runs at ---

    def test_it_leaves_others_alone(self) -> None:
        for quest in (replace(LEARNS, leap="none"), replace(LEARNS, leap="learned", leaps=3)):
            self.player.quest = quest
            for _ in range(round(30 / TICK)):
                self.step()
                self.assertIsNone(self.bull.runs)
            self.assertEqual(self.player.hp, self.player.stats.max_hp)

    def test_it_waits_until_they_come_on_the_sand(self) -> None:
        self.player.position = YARD_SPAWN
        for _ in range(round(20 / TICK)):
            self.step()
            self.assertIsNone(self.bull.runs)

    def test_it_reaches_everybody(self) -> None:
        for tile in sorted(BULL_GROUND):
            self.player.position = tile
            self.run_until(lambda: self.bull.runs is not None)
            run = self.bull.runs
            self.assertTrue(run.is_at(tile, 0.75), tile)
            self.assertGreaterEqual(distance(run.start, tile), RUN_UP - 1)
            self.assertGreater(run.meets_in(tile, 0), LATEST)  # there is time to see it coming
            self.assertTrue(YARD.is_free(run.lands_at(tile)))
            self.player.position = YARD_SPAWN
            self.run_until(lambda: self.bull.runs is None)

    def test_two_learn_in_turn(self) -> None:
        other = self.add_player("Jonas", (17, 24))
        aims = []
        for _ in range(4):
            self.run_until(lambda: self.bull.runs is not None)
            aims.append(self.bull.last_pupil)
            self.run_until(lambda: self.bull.runs is None)
            self.player.position, other.position = MIDDLE, (17, 24)
        self.assertEqual(aims[:2], aims[2:])
        self.assertNotEqual(aims[0], aims[1])

    # --- Around it ---

    def test_nobody_walks_through_it(self) -> None:
        self.player.quest = replace(LEARNS, leap="none")
        x, y = self.bull.unit.position
        self.player.position = x - 2, y
        self.assertFalse(self.yard.move(self.player, "right"))
        self.state.player.tile = x - 2, y
        self.assertIn((x - 1, y), self.state.blocked)
        self.player.position = x, y  # it has stopped right there
        self.assertTrue(self.yard.move(self.player, "right"))

    def test_the_client_sees_the_same_bull(self) -> None:
        self.assertIsInstance(self.state.bull, BullUnit)
        differs = 0
        for _ in range(round(30 / TICK)):
            self.step()
            # One diagonal step, and a little more while it gains speed.
            self.assertLess(distance(self.state.bull.position, self.bull.unit.position), 1.8)
            self.player.position = MIDDLE
            differs = differs + 1 if (self.state.bull.body == frozenset()) != self.bull.unit.is_running else 0
            self.assertLessEqual(differs, 1)  # one of them stops a moment earlier

    def test_it_does_not_come_to_ariadne(self) -> None:
        self.assertGreaterEqual(min(distance(tile, ARIADNE_TILE) for tile in BULL_GROUND), 3)
        self.assertEqual(len(body_of_bull(MIDDLE)), 9)

    # --- The player ---

    def test_weapons_stay_by_the_door(self) -> None:
        self.assertIsNone(self.player.weapon)
        self.assertIsNone(self.state.player.weapon)
        self.assertEqual(weapon_of(replace(LEARNS, place="throne"), Profile("Ona")), "trident")

    def test_ariadne_does_not_begin_again(self) -> None:
        learned = replace(LEARNS, leap="learned", leaps=LEAPS)
        self.assertEqual(learned.after_talk(speaker="ariadne"), replace(learned, has_thread=True))
        self.assertEqual(learned.after_leap(), learned)
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(learned)))), learned)

    def test_the_thrown_one_gets_up(self) -> None:
        self.wait_for(0)
        self.run_until(lambda: self.state.player.is_down)
        self.assertEqual(self.state.player.tile, self.player.position)
        for _ in range(round(TOSSED_FOR / TICK) + 1):
            self.step()
        self.assertFalse(self.state.player.is_down)
        self.assertEqual(self.state.player.position, self.player.position)

    def test_hints(self) -> None:
        lesson, me = BullLesson(), self.state.player
        me.tile = me.position = MIDDLE

        def hint() -> str:
            return lesson.hint(me, self.state.quest, self.state.bull)

        self.assertEqual(hint(), "Stovėk smėlyje. Jautis pats pasileis į tave")
        self.run_until(lambda: self.bull.runs is not None)
        self.assertEqual(hint(), "Stovėk. Kai ratas pažaliuos, spausk tarpą")
        self.wait_for(0.7)
        self.assertEqual(hint(), "Tarpas: šok!")
        self.assertEqual(lesson.hint(me, replace(LEARNS, leap="none"), self.state.bull), "")


if __name__ == "__main__":
    unittest.main()

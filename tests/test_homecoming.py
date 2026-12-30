import random
import unittest
from dataclasses import replace
from unittest.mock import patch

from client.core.state import GameState
from server.homecoming import DUSK_LASTS, LONGEST_STORY, LONGEST_TALK, LOOKS_AROUND_FOR, PLACES, REFUGES, SHORTEST_TALK, Homecoming
from server.messages import InitEvent
from server.polyphemus import FIRE, ROCKS_AT_FIRST, SPARES_SHEEP_FOR, STRIKES_AT_MOST_FROM, TIGHT, WAITS_AT, Polyphemus
from server.world import World
from shared.cave import CAVE_BLOCKED, CAVE_SPAWN, ROCK_PILES, from_wall
from shared.homecoming import (
    CLUB_LASTS, CLUB_SIDE, FIREWOOD, HIS_TILE, LANE, RISES_IN, ROLL_TIME, SETS_OFF, SITS_DOWN_IN, STAGES, STONE_TILE, has_come,
)
from shared.levels import POLYPHEMUS_XP
from shared.places import CAVE
from shared.polyphemus import (
    BLIND_BELOW, GIANT_BLOWS, GIANT_HP_FOR_EACH_HELPER, POUND, RUBS_EYE, SWEEP, THROW, THROWS_BELOW, middle_of_pillar, pillar_on_way,
)
from shared.profile import Profile
from shared.quests import Quest
from shared.units import STATS, distance
from shared.world import neighbor, tiles_of
from tests.test_cave import reachable

INSIDE = Quest("returned", place="cave", lycaon="told", icarus="seen", has_seen_cave=True)


CAVE_FREE = reachable(CAVE) - tiles_of(FIREWOOD)


class CaveTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(CAVE)
        self.homecoming = Homecoming(self.world)
        self.now = 100.0
        self.states: list[GameState] = []
        self.wins_at_once = True  # nobody has to fight in the tests about other things
        self.reads_at_once = True  # what he tells after the fight

    def enter(self, name: str = "Jonas"):
        """A player comes through the opening. Returns the player and what their client sees."""
        player = self.world.add_player(Profile(name), quest=INSIDE, door=CAVE.doors[0])
        self.pass_events()
        state = GameState()
        state.apply_message(InitEvent(
            client_id=player.id, units={u.id: u.info() for u in self.world.units.values()}, quest=INSIDE, xp=0,
            cave=self.homecoming.event(self.now),
        ).model_dump(mode="json"))
        self.states.append(state)
        return player, state

    def pass_events(self) -> None:
        for event in self.world.take_events():
            for state in self.states:
                state.apply_message(event.model_dump(mode="json"))

    def run_time(self, seconds: float, every=lambda: None) -> None:
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.homecoming.think(self.now)
            self.pass_events()
            if self.homecoming.stage == "fight" and self.wins_at_once:
                self.kinds("polyphemus")[0].hp = 1
            if self.homecoming.stage == "peace" and self.reads_at_once:
                for player in self.kinds("player"):
                    self.homecoming.hear(player)
            every()

    def run_until(self, stage, every=lambda: None) -> float:
        """Returns how long it took."""
        start = self.now
        while self.homecoming.stage != stage:
            self.run_time(0.05, every)
            self.assertLess(self.now - start, 200, f"{stage} never comes")
        return self.now - start

    def kinds(self, kind):
        return [unit for unit in self.world.units.values() if unit.kind == kind]


class HomecomingTest(CaveTestCase):
    def test_nothing_happens_in_an_empty_cave(self) -> None:
        self.run_time(300)
        self.assertEqual((self.homecoming.stage, self.world.units), ("day", {}))

    def test_the_stages_follow_each_other(self) -> None:
        self.enter()
        self.assertAlmostEqual(self.run_until("dusk"), LOOKS_AROUND_FOR, delta=0.2)
        self.assertAlmostEqual(self.run_until("wood"), DUSK_LASTS, delta=0.2)
        for stage in STAGES[3:]:
            self.run_until(stage)
        self.run_time(100)
        self.assertEqual(self.homecoming.stage, "open")

    def test_he_does_not_come_too_late(self) -> None:
        self.enter()
        self.assertLess(self.run_until("home"), 60)

    def test_sheep_walk_to_their_places(self) -> None:
        self.enter()
        self.run_until("home")
        self.run_time(10)
        sheep = self.kinds("sheep")
        self.assertEqual({unit.position for unit in sheep}, set(PLACES))
        bodies = [tile for unit in sheep for tile in unit.body]
        self.assertEqual(len(bodies), len(set(bodies)))  # they do not stand in each other
        self.assertFalse(set(bodies) & (LANE | tiles_of(FIREWOOD) | CAVE.blocked))

    def test_he_rolls_the_stone_and_stands_by_the_fire(self) -> None:
        self.enter()
        self.run_until("shut")
        giant = self.kinds("polyphemus")[0]
        self.run_time(ROLL_TIME, lambda: self.assertEqual(giant.position, STONE_TILE))
        self.run_until("home")
        self.assertEqual(giant.position, HIS_TILE)
        self.run_until("dawn")
        self.run_time(SETS_OFF)
        self.run_time(ROLL_TIME, lambda: self.assertEqual(giant.position, STONE_TILE))
        self.run_until("open")
        self.assertEqual(giant.position, HIS_TILE)

    def test_nobody_is_in_the_way(self) -> None:
        """Three players stand right in the opening, and nothing walks through them."""
        players = [self.enter(name)[0] for name in ("Jonas", "Ona", "Petras")]
        self.assertTrue(all(player.position in LANE for player in players))

        def check():
            if self.homecoming.stage not in ("day", "dusk", "open"):
                bodies = {tile for unit in self.world.units.values() if unit.kind != "player" for tile in unit.body}
                for player in players:
                    self.assertNotIn(player.position, bodies | tiles_of(FIREWOOD) | CAVE.blocked)
            self.assertEqual(len({player.position for player in players}), 3)

        self.run_until("open", check)

    def test_the_way_out(self) -> None:
        """Closed from the firewood to the morning, and free again after it."""
        player, state = self.enter()
        self.run_until("wood")
        self.assertTrue(state.is_door_shut)
        player.position = CAVE_SPAWN
        self.assertFalse(self.world.pass_door(player))
        self.run_until("dawn")
        player.position = CAVE_SPAWN
        self.assertFalse(self.world.pass_door(player))
        self.run_until("open")
        self.assertFalse(state.is_door_shut)
        player.position = CAVE_SPAWN
        self.assertTrue(self.world.pass_door(player))
        self.assertEqual(player.quest.place, "forest")

    def test_everywhere_can_be_reached_at_night(self) -> None:
        """Nobody gets locked between the giant, the sheep and the walls."""
        self.enter()
        self.run_until("home")
        self.run_time(10)
        player = self.kinds("player")[0]
        blocked = self.world._blocked_for(player)
        night = type("Night", (), {"spawn": CAVE_SPAWN, "blocked": blocked})
        free = {tile for tile in reachable(CAVE) if tile not in blocked}
        self.assertEqual(reachable(night), free)

    def test_it_begins_again_when_everybody_has_left(self) -> None:
        for stage in ("dusk", "flock", "shut", "home", "club", "fight", "beaten", "peace", "rises", "open"):
            player, _ = self.enter()
            self.run_until(stage)
            self.world.remove(player.id)
            self.run_time(0.1)
            self.assertEqual((self.homecoming.stage, self.world.units), ("day", {}))
            self.assertEqual((self.world.closed, self.world.is_door_shut), (frozenset(), False))
            self.states.clear()

    def test_everybody_sees_the_same(self) -> None:
        _, jonas = self.enter()
        for stage in ("flock", "shut", "home"):
            self.run_until(stage)
            self.run_time(1.5)
            player, state = self.enter(stage)  # somebody comes in the middle of it
            self.assertNotIn(player.position, self.world.closed)
            self.assertEqual(state.cave_stage, jonas.cave_stage)
            self.assertAlmostEqual(self.homecoming.event(self.now).seconds, 1.5, delta=0.1)
        self.run_until("open")
        for state in self.states:
            self.assertEqual({i: u.tile for i, u in state.units.items()}, {i: u.position for i, u in self.world.units.items()})
            self.assertEqual(state.blocked, self.world._blocked_for(self.world.units[state.client_id]))

    def test_nobody_can_hurt_him_before_the_fight(self) -> None:
        player, state = self.enter()
        self.run_until("home")
        giant = self.kinds("polyphemus")[0]
        player.position = (HIS_TILE[0], HIS_TILE[1] + 2)
        self.assertLessEqual(distance(player.position, giant.position), STATS["player"].reach)
        self.assertFalse(self.world.attack(player, giant.id, self.now))
        self.assertEqual(state.living_enemies, {})


class FightTestCase(CaveTestCase):
    """The same cave, but now the players really have to beat him."""

    def setUp(self) -> None:
        super().setUp()
        self.wins_at_once = False

    def begin(self, *names: str):
        """Returns the giant and the players when the fight begins."""
        players = [self.enter(name)[0] for name in names or ("Jonas",)]
        self.run_until("home")
        self.run_time(SHORTEST_TALK)
        for player in players:
            self.homecoming.hear(player)
        self.run_until("fight")
        return self.kinds("polyphemus")[0], *players

    def swings(self) -> list[int]:
        """The slot of every blow that begins from now on."""
        slots, swing = [], self.world.swing

        def note(unit, slot, *rest):
            slots.append(slot)
            swing(unit, slot, *rest)

        self.world.swing = note
        return slots


class FightTest(FightTestCase):
    def test_he_waits_until_everybody_has_read(self) -> None:
        jonas, _ = self.enter()
        ona, _ = self.enter("Ona")
        self.run_until("home")
        self.homecoming.hear(jonas)
        self.run_time(20)
        self.assertEqual(self.homecoming.stage, "home")
        self.homecoming.hear(ona)
        self.assertLess(self.run_until("club"), 0.2)

    def test_he_does_not_wait_forever(self) -> None:
        self.enter()
        self.run_until("home")
        self.assertAlmostEqual(self.run_until("club"), LONGEST_TALK, delta=0.2)

    def test_he_takes_the_club(self) -> None:
        self.enter()
        self.run_until("club")
        self.run_time(1.05)
        giant = self.kinds("polyphemus")[0]
        self.assertEqual(giant.position, CLUB_SIDE)
        self.assertAlmostEqual(self.run_until("fight"), CLUB_LASTS - 1.05, delta=0.2)
        self.assertEqual(giant.position, HIS_TILE)  # not beside the pillar, where he would have no room
        self.assertNotIn(HIS_TILE, TIGHT)
        self.assertEqual(self.states[0].strong_foe.kind, "polyphemus")

    def test_whoever_stands_still_gets_hurt(self) -> None:
        giant, player = self.begin()
        self.run_time(8)
        self.assertLess(player.hp, player.stats.max_hp)
        self.assertLessEqual(distance(giant.position, player.position), STRIKES_AT_MOST_FROM)

    def test_running_away_in_time_helps(self) -> None:
        giant, player = self.begin()
        for slot, blow in enumerate(GIANT_BLOWS):
            giant.position, player.position = (22, 23), (20, 23)
            way = (-1, 0)
            for away, is_hurt in (((20, 23), True), ((22, 26), slot == SWEEP), ((26, 23), False)):
                player.hp, player.position = player.stats.max_hp, away
                self.world.swing(giant, slot, blow, way, self.now)
                self.world.tick(self.now + blow.hits_at[0] - 0.05)
                self.assertEqual(player.hp, player.stats.max_hp)
                self.world.tick(self.now + blow.hits_at[0] + 0.05)
                self.assertEqual(player.hp < player.stats.max_hp, is_hurt, (slot, away))

    def test_he_uses_both_blows(self) -> None:
        giant, player = self.begin()
        player.stats = replace(player.stats, max_hp=100000)
        player.hp = 100000
        slots = self.swings()
        self.run_time(60)
        self.assertEqual(slots[0], POUND)
        self.assertEqual(set(slots), {POUND, SWEEP})
        self.assertGreater(len(slots), 12)

    def test_he_reaches_everybody(self) -> None:
        """There is no place in the cave where a player is always safe from him."""
        free = reachable(CAVE) - tiles_of(FIREWOOD)
        roomy = [tile for tile in free if tile not in TIGHT]
        for tile in free:
            self.assertLessEqual(min(distance(tile, his) for his in roomy), STRIKES_AT_MOST_FROM, tile)

    def test_he_spares_the_sheep(self) -> None:
        """He never swings at a sheep, but he does not let anybody hide behind it for long."""
        giant, player = self.begin()
        player.stats = replace(player.stats, max_hp=100000)
        player.hp = 100000
        swing = self.world.swing

        def check(unit, slot, blow, way, now):
            for sheep in self.kinds("sheep"):
                self.assertFalse(any(blow.can_hit(unit.position, way, tile) for tile in sheep.body))
            swing(unit, slot, blow, way, now)

        self.world.swing = check
        for sheep in self.kinds("sheep"):
            x, y = sheep.position
            player.position = min((tile for tile in CAVE_FREE if tile not in sheep.body), key=lambda tile: distance(tile, (x, y)))
            health = []
            self.run_time(SPARES_SHEEP_FOR + 25, lambda: health.append(player.hp))
            self.assertLess(min(health), 100000, sheep.position)
            self.world.set_hp(player, 100000)

    def test_he_never_walks_into_anybody(self) -> None:
        giant, *players = self.begin("Jonas", "Ona")
        for player in players:
            player.stats = replace(player.stats, max_hp=100000)
            player.hp = 100000

        def check():
            others = [unit for unit in self.world.units.values() if unit is not giant]
            for unit in others:
                self.assertFalse(giant.body & unit.body, (unit.kind, unit.position))

        self.run_time(90, check)

    def test_helpers_make_him_stronger(self) -> None:
        giant, _ = self.begin()
        self.assertEqual(giant.stats.max_hp, STATS["polyphemus"].max_hp)
        self.enter("Ona")
        self.run_time(0.2)
        self.assertEqual(giant.stats.max_hp, STATS["polyphemus"].max_hp + GIANT_HP_FOR_EACH_HELPER)
        self.assertEqual(self.states[0].polyphemus.stats.max_hp, giant.stats.max_hp)

    def test_after_a_defeat_he_goes_away_from_the_opening(self) -> None:
        giant, player = self.begin()
        self.world.set_hp(player, 0)
        player.respawn_at = self.now + 8
        self.run_time(7.5)
        self.assertLess(distance(giant.position, WAITS_AT), 1.5)
        self.run_time(1)
        self.assertTrue(player.is_alive)
        self.assertNotIn(player.position, giant.body)
        self.assertEqual(self.homecoming.stage, "fight")

    def test_a_blow_beats_him_but_he_lives(self) -> None:
        giant, player = self.begin()
        self.homecoming.fighter.furious_since = 0.0  # already
        self.world.set_hp(giant, 5)
        giant.lost_to = {player.id: giant.stats.max_hp - 5}
        giant.position, player.position = (22, 23), (20, 23)
        self.assertTrue(self.world.attack(player, giant.id, self.now))
        before = player.xp
        won = []
        with patch.object(self.homecoming, "think", wraps=self.homecoming.think) as think:
            think.side_effect = lambda now: won.extend(Homecoming.think(self.homecoming, now))
            self.run_time(0.5)
        self.assertEqual(self.homecoming.stage, "beaten")
        self.assertTrue(giant.is_alive)
        self.assertEqual(won, [player])
        self.assertEqual(player.xp, before + POLYPHEMUS_XP)
        self.assertFalse(self.world.attack(player, giant.id, self.now + 5))
        self.assertIsNone(self.states[0].strong_foe)
        place = giant.position
        self.run_time(SITS_DOWN_IN + RISES_IN - 1, lambda: self.assertEqual(giant.position, place))
        self.run_until("open")
        self.assertEqual(giant.position, HIS_TILE)

    def test_nobody_can_stop_him_from_opening_the_cave(self) -> None:
        giant, player = self.begin()
        self.wins_at_once = True
        self.run_until("beaten")

        def stand_there():
            if self.homecoming.stage in ("beaten", "peace", "rises"):
                player.position = (HIS_TILE[0], HIS_TILE[1] + 1)

        self.assertLess(self.run_until("open", stand_there), 60)

    def test_the_way_out_is_closed_during_the_fight(self) -> None:
        _, player = self.begin()
        player.position = CAVE_SPAWN
        self.assertFalse(self.world.pass_door(player))
        self.assertTrue(has_come("fight", "shut"))

    def test_the_brain_is_forgotten_when_everybody_leaves(self) -> None:
        _, player = self.begin()
        self.assertIsInstance(self.homecoming.fighter, Polyphemus)
        self.world.remove(player.id)
        self.run_time(0.1)
        self.assertIsNone(self.homecoming.fighter)
        self.assertEqual(self.homecoming.heard, set())


class RocksTest(FightTestCase):
    """The second part of the fight."""

    def begin(self, *names: str):
        giant, *players = super().begin(*names)
        self.world.set_hp(giant, round(giant.stats.max_hp * THROWS_BELOW) - 50)
        for player in players:
            player.stats = replace(player.stats, max_hp=100000)
            player.hp = 100000
        return giant, *players

    def note(self, kind: str) -> list:
        """Every message of this kind that is sent from now on."""
        found, take = [], self.world.take_events

        def look():
            events = take()
            found.extend(event for event in events if event.type == kind)
            return events

        self.world.take_events = look
        return found

    def throw_at(self, tile):
        """He stands at the southern pile, and the player at this tile. Returns the place where the rock falls, and the lost HP."""
        giant, player = self.begin()
        fighter, rocks = self.homecoming.fighter, self.note("rock")
        self.run_time(8)  # the sheep hide
        giant.position = fighter.pile = (20, 26)
        fighter.things_done, fighter.rock, fighter.aims_at, fighter.busy_until = 0, None, None, self.now
        player.position = tile
        rocks.clear()
        while not rocks:
            self.run_time(0.05)
        player.hp = 100000
        while fighter.rock:
            self.run_time(0.05)
        return rocks[0], 100000 - player.hp

    def test_he_does_not_throw_too_early(self) -> None:
        giant, player = super().begin()
        player.stats = replace(player.stats, max_hp=100000)
        player.hp = 100000
        slots = self.swings()
        rocks = self.note("rock")
        self.run_time(30)
        self.assertTrue(slots)
        self.assertEqual(rocks, [])

    def test_clients_know_where_every_rock_falls(self) -> None:
        self.begin()
        rocks, skills = self.note("rock"), self.note("skill")
        seen = []

        def every():
            rock = self.states[0].rock
            if rock and (not seen or rock is not seen[-1]):
                seen.append(rock)
            if skills and skills[-1].slot != THROW:
                self.assertIsNone(rock)

        self.run_time(60, every)
        self.assertEqual([rock.end for rock in seen], [rock.end for rock in rocks])

    def test_he_goes_to_the_piles_and_throws(self) -> None:
        giant, player = self.begin()
        rocks, places = self.note("rock"), set()
        every = lambda: places.add(giant.position) if self.homecoming.fighter.aims_at else None
        self.run_time(80, every)
        self.assertLessEqual(places, set(ROCK_PILES))
        self.assertGreater(len(places), 1)
        self.assertGreater(len(rocks), 2 * ROCKS_AT_FIRST)

    def test_whoever_stands_still_gets_hurt_by_a_rock(self) -> None:
        rock, lost = self.throw_at((21, 22))
        self.assertFalse(rock.hits_pillar)
        self.assertGreater(lost, 0)

    def test_a_pillar_saves_the_player_and_breaks(self) -> None:
        behind = (14, 23)
        self.assertEqual(pillar_on_way((20, 26), behind, ()), 2)
        rock, lost = self.throw_at(behind)
        self.assertTrue(rock.hits_pillar)
        self.assertEqual(rock.end, middle_of_pillar(2))
        self.assertEqual(lost, 0)
        self.assertEqual((self.homecoming.fighter.broken_pillars, self.states[0].broken_pillars), ({2}, {2}))
        _, late = self.enter("Ona")
        self.assertEqual(late.broken_pillars, {2})
        self.assertIsNone(pillar_on_way((20, 26), behind, {2}))
        for state in self.states:
            self.world.remove(state.client_id)
        self.run_time(0.1)
        _, state = self.enter("Petras")
        self.assertEqual(state.broken_pillars, set())

    def test_from_every_pile_somebody_can_hide(self) -> None:
        for pile in ROCK_PILES:
            hidden = {pillar_on_way(pile, tile, ()) for tile in CAVE_FREE if tile != pile}
            self.assertGreaterEqual(len(hidden - {None}), 3, pile)

    def test_rocks_do_not_fall_on_sheep_or_into_walls(self) -> None:
        giant, player = self.begin()
        rocks = self.note("rock")
        for sheep in self.kinds("sheep") * 2:
            player.position = min((tile for tile in CAVE_FREE if tile not in sheep.body | giant.body), key=lambda tile: distance(tile, sheep.position))
            before = len(rocks)
            self.run_time(12)
            for rock in rocks[before:]:
                self.assertTrue(rock.hits_pillar or tuple(map(round, rock.end)) not in CAVE_BLOCKED or rock.end in ROCK_PILES.values(), rock)
        self.assertGreater(len(rocks), 5)

    def test_sheep_do_not_close_his_way(self) -> None:
        self.assertLessEqual(set(REFUGES), {tile for tile in CAVE_FREE})
        giant, player = self.begin()
        self.run_time(15)
        fighter = self.homecoming.fighter
        self.assertEqual(len({walker.goal for walker in self.homecoming.sheep}), len(PLACES))
        self.assertLessEqual({unit.position for unit in self.kinds("sheep")}, set(REFUGES))
        player.position = (12, 23)
        self.assertLessEqual(set(ROCK_PILES), fighter._reachable())

    def test_he_throws_at_everybody_in_turn(self) -> None:
        self.begin("Jonas", "Ona", "Petras")
        self.run_time(60)
        shares = self.homecoming.fighter.rocks_for.values()
        self.assertEqual(len(shares), 3)
        self.assertLessEqual(max(shares) - min(shares), 1)

    def test_a_rock_of_the_beaten_hurts_nobody(self) -> None:
        giant, player = self.begin()
        while not self.homecoming.fighter.rock:
            self.run_time(0.05)
        self.world.set_hp(giant, 1)
        health = player.hp
        self.run_time(4)
        self.assertEqual(self.homecoming.stage, "beaten")
        self.assertGreaterEqual(player.hp, health)

    def test_the_piles_lie_by_the_wall(self) -> None:
        for (x, y), (pile_x, pile_y) in ROCK_PILES.items():
            self.assertNotIn((x, y), TIGHT)
            self.assertIn((int(pile_x), int(pile_y)), CAVE_BLOCKED)
            self.assertGreater(from_wall(pile_x, pile_y), 0)
            self.assertLess(distance((x + 0.5, y + 0.5), (pile_x, pile_y)), 3)


class PeaceTest(CaveTestCase):
    """He sits on the ground and tells who his father is."""

    def begin(self, *names: str):
        self.reads_at_once = False
        players = [self.enter(name)[0] for name in names or ("Jonas",)]
        self.run_until("peace")
        return players

    def test_he_waits_until_it_is_read(self) -> None:
        player, = self.begin()
        self.run_time(30)
        self.assertEqual(self.homecoming.stage, "peace")
        self.assertFalse(player.quest.knows_father)
        self.world.progressed.clear()
        self.homecoming.hear(player)
        self.assertTrue(player.quest.knows_father)
        self.assertEqual(self.world.progressed, [player])  # so it is saved
        self.assertLess(self.run_until("open"), 40)

    def test_he_waits_for_everybody(self) -> None:
        jonas, ona = self.begin("Jonas", "Ona")
        self.homecoming.hear(jonas)
        self.run_time(20)
        self.assertEqual(self.homecoming.stage, "peace")
        self.homecoming.hear(ona)
        self.run_time(0.1)
        self.assertEqual(self.homecoming.stage, "rises")

    def test_he_does_not_wait_for_somebody_who_has_left(self) -> None:
        jonas, ona = self.begin("Jonas", "Ona")
        self.homecoming.hear(jonas)
        self.world.remove(ona.id)
        self.run_time(SHORTEST_TALK + 0.1)
        self.assertEqual(self.homecoming.stage, "rises")

    def test_he_does_not_wait_forever(self) -> None:
        """Who reads slowly can finish later, but who comes later has not heard him."""
        player, = self.begin()
        self.run_time(LONGEST_STORY + 0.5)
        self.assertEqual(self.homecoming.stage, "rises")
        late, _ = self.enter("Ona")
        self.run_until("open")
        for unit in (player, late):
            self.homecoming.hear(unit)
        self.assertEqual((player.quest.knows_father, late.quest.knows_father), (True, False))

    def test_the_words_before_the_fight_do_not_count(self) -> None:
        self.reads_at_once = False
        player, _ = self.enter()
        self.run_until("home")
        self.homecoming.hear(player)
        self.run_until("peace")
        self.run_time(5)
        self.assertEqual(self.homecoming.stage, "peace")
        self.assertFalse(player.quest.knows_father)

    def test_the_client_learns_it(self) -> None:
        self.assertTrue(GameState._read_quest(replace(INSIDE, knows_father=True).__dict__).knows_father)
        self.assertFalse(GameState._read_quest(INSIDE.__dict__).knows_father)


class SmokeTest(FightTestCase):
    """The third part of the fight: he only listens."""

    def begin(self, *names: str):
        """The fight, until he has rubbed his eye and begins to listen. The first player stands far from him."""
        giant, *players = super().begin(*names)
        for player in players:
            player.stats = replace(player.stats, max_hp=100000)
            player.hp = 100000
        players[0].position = (12, 20)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)
        while not self.homecoming.fighter.is_blind:
            self.run_time(0.05)
        self.run_time(RUBS_EYE)
        return giant, *players

    def walk(self, player, seconds: float) -> None:
        """Back and forth, a step every quarter of a second."""
        for _ in range(round(seconds / 0.25)):
            any(self.world.move(player, direction) for direction in random.sample(["up", "down", "left", "right"], 4))
            self.run_time(0.25)

    def test_he_strikes_the_fire_and_sees_nothing(self) -> None:
        giant, _ = FightTestCase.begin(self)
        slots = self.swings()
        self.run_time(8)
        self.assertFalse(self.homecoming.fighter.is_blind)
        self.assertIsNone(self.states[0].smoke_lasts)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)
        slots.clear()
        while not self.homecoming.fighter.is_blind:
            self.run_time(0.05)
        self.assertEqual(slots[-1], POUND)
        self.assertLess(distance(giant.position, FIRE), 3)
        self.assertIsNotNone(self.states[0].smoke_lasts)

    def test_the_fire_is_struck_also_after_the_rocks(self) -> None:
        giant, player = FightTestCase.begin(self)
        player.stats = replace(player.stats, max_hp=100000)
        player.hp = 100000
        self.world.set_hp(giant, round(giant.stats.max_hp * THROWS_BELOW))
        self.run_time(30)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)
        self.run_time(25)
        self.assertTrue(self.homecoming.fighter.is_blind)

    def test_he_feels_nothing_until_he_listens(self) -> None:
        giant, player = FightTestCase.begin(self)
        player.position = (12, 20)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)
        self.run_time(0.05)
        health = giant.hp
        while not self.homecoming.fighter.is_blind:
            self.world._wound(giant, player, 60, self.now)
            self.run_time(0.05)
        self.world._wound(giant, player, 60, self.now)
        self.assertEqual(giant.hp, health)
        self.assertEqual(self.homecoming.stage, "fight")
        self.run_time(RUBS_EYE + 0.1)
        self.world._wound(giant, player, 60, self.now)
        self.assertEqual(giant.hp, health - 60)

    def test_a_sheep_that_goes_away_keeps_its_goal(self) -> None:
        giant, player = self.begin()
        walker = self.homecoming.sheep[0]
        self.homecoming._send_away(walker.unit.id)
        goal = walker.goal
        self.assertNotEqual(goal, walker.unit.position)
        self.run_time(1)
        self.assertFalse(walker.has_come)
        self.homecoming._send_away(walker.unit.id)
        self.assertEqual(walker.goal, goal)

    def test_nobody_can_keep_him_from_the_fire(self) -> None:
        giant, player = FightTestCase.begin(self)
        player.stats = replace(player.stats, max_hp=100000)
        player.hp = 100000
        self.run_time(0.1)
        giant.position = (28, 21)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)

        def stand_in_his_way():
            near = [tile for tile in CAVE_FREE if 2 <= distance(tile, giant.position) < 2.5]
            player.position = min(near, key=lambda tile: distance(tile, FIRE))

        self.run_time(25, stand_in_his_way)
        self.assertTrue(self.homecoming.fighter.is_blind)

    def test_he_passes_by_who_stands_still(self) -> None:
        for place in ((12, 20), (17, 22), (24, 21)):
            with self.subTest(place=place):
                self.setUp()
                giant, player = self.begin()
                player.position = place
                self.run_time(0.1)
                self.homecoming.fighter.sound = None
                slots, places = self.swings(), set()
                self.run_time(60, lambda: places.add(giant.position))
                self.assertEqual(slots, [])
                self.assertGreater(len(places), 10)
                self.assertEqual(player.hp, 100000)

    def test_he_comes_near_who_stands_still(self) -> None:
        giant, player = self.begin()
        away = []
        self.run_time(90, lambda: away.append(distance(giant.position, player.position)))
        self.assertLess(min(away), 4.1)

    def test_he_strikes_who_walks(self) -> None:
        giant, player = self.begin()
        slots = self.swings()
        self.walk(player, 60)
        self.assertGreater(len(slots), 0)

    def test_he_hears_nothing_while_his_club_makes_noise(self) -> None:
        giant, player = self.begin()
        fighter = self.homecoming.fighter
        self.walk(player, 0.25)
        slots = self.swings()
        while not slots:
            self.walk(player, 0.25)
        health = player.hp
        while self.now < fighter.deaf_until - 0.3 and distance(player.position, giant.position) < 7:
            self.walk_away(player, giant)
        self.assertIsNone(fighter.sound)
        slots.clear()
        self.run_time(20)
        self.assertEqual(slots, [])
        self.assertLessEqual(health - player.hp, 60)

    def walk_away(self, player, giant) -> None:
        """One step."""
        blocked = self.world._blocked_for(player)
        ways = [way for way in ("up", "down", "left", "right") if neighbor(player.position, way, blocked)]
        self.world.move(player, max(ways, key=lambda way: distance(neighbor(player.position, way, blocked), giant.position)))
        self.run_time(0.25)

    def test_he_strikes_back_where_he_was_hit_from(self) -> None:
        giant, player = self.begin()
        while distance(giant.position, player.position) > STRIKES_AT_MOST_FROM:
            self.run_time(0.05)
        slots = self.swings()
        self.world._wound(giant, player, 1, self.now)
        self.run_time(5)
        self.assertTrue(slots)
        self.assertLess(player.hp, 100000)

    def test_only_the_loud_one_is_struck(self) -> None:
        giant, quiet, loud = self.begin("Ona", "Jonas")
        quiet.position, loud.position = (12, 20), (27, 21)
        self.run_time(0.1)
        self.homecoming.fighter.sound = None
        heard, visited = set(), {loud.position}
        for _ in range(100):
            self.walk(loud, 0.25)
            visited.add(loud.position)
            if self.homecoming.fighter.sound:
                heard.add(self.homecoming.fighter.sound.tile)
        self.assertTrue(heard)
        self.assertLessEqual(heard, visited)

    def test_newcomers_see_the_smoke_and_it_is_gone_on_a_new_evening(self) -> None:
        giant, player = self.begin()
        _, late = self.enter("Ona")
        self.assertGreater(late.smoke_lasts, 100)
        for unit in self.kinds("player"):
            self.world.remove(unit.id)
        self.run_time(0.1)
        _, state = self.enter("Petras")
        self.assertIsNone(state.smoke_lasts)

    def test_sheep_are_not_struck_with_the_fire(self) -> None:
        giant, player = FightTestCase.begin(self)
        sheep = self.kinds("sheep")[0]
        walker = next(walker for walker in self.homecoming.sheep if walker.unit is sheep)
        sheep.position = walker.goal = (22, 21)
        self.world.set_hp(giant, round(giant.stats.max_hp * BLIND_BELOW) - 20)
        swing, struck = self.world.swing, []

        def note(unit, slot, skill, way, now):
            struck.extend(tile for sheep in self.kinds("sheep") for tile in sheep.body if skill.can_hit(unit.position, way, tile))
            swing(unit, slot, skill, way, now)

        self.world.swing = note
        self.run_time(25)
        self.assertTrue(self.homecoming.fighter.is_blind)
        self.assertEqual(struck, [])

    def test_he_can_be_beaten_in_the_smoke(self) -> None:
        giant, player = self.begin()
        self.world._wound(giant, player, 5000, self.now)
        self.run_until("open")
        self.assertEqual(giant.position, (15, 19))


if __name__ == "__main__":
    unittest.main()

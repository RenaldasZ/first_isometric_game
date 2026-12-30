import random
import unittest

from client.core.beast_unit import BeastUnit
from client.core.state import GameState
from client.core.unit import Unit as SeenUnit
from server.boar import Boar
from server.charger import charge_end, distance_to_line
from server.herd import HERD_SIZE, HOMES, OUT_OF_SIGHT, PATIENCE, RETURN_TIME, Herd
from server.messages import ChargeEvent, DazeEvent, GoreEvent, ScrapeEvent
from server.world import Unit, World
from shared.levels import BOAR_XP
from shared.pathfinding import find_path
from shared.profile import Profile
from shared.quests import Quest
from shared.units import CHARGING, GAITS, STATS, distance
from shared.world import AITHRA_TILE, FREE_TILES, HAY_TILES, SPAWN_TILE

HOME = (11, 32)


class BoarTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(5)
        self.world = World()
        self.unit = self.world.add(Unit("boar", home=HOME, respawn_time=1e9))
        self.boar = Boar(self.world, self.unit)
        self.player = self.add_player("Jonas", (HOME[0] + 1, HOME[1]))
        self.now = 100.0
        self.world.take_events()

    def add_player(self, name, tile):
        player = self.world.add_player(Profile(name), quest=Quest("growing"))
        player.position = tile
        return player

    def run_time(self, seconds, until=None):
        """Returns the events. Stops earlier when an event of this kind comes."""
        events = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.boar.think(self.now)
            new = self.world.take_events()
            events += new
            if until and any(isinstance(event, until) for event in new):
                break
        return events

    def hit(self, player=None):
        player = player or self.player
        self.assertTrue(self.world.attack(player, self.unit.id, self.now))
        self.run_time(0.3)

    def test_it_does_not_start_a_fight(self) -> None:
        events = self.run_time(60)
        self.assertFalse([e for e in events if isinstance(e, (ScrapeEvent, ChargeEvent))])
        self.assertEqual(self.player.hp, self.player.stats.max_hp)
        self.assertLessEqual(distance(self.unit.position, HOME), 2.5)

    def test_it_hits_whoever_stands_still(self) -> None:
        self.hit()
        events = self.run_time(5, until=GoreEvent)
        kinds = [type(e) for e in events if isinstance(e, (ScrapeEvent, ChargeEvent, GoreEvent))]
        self.assertEqual(kinds, [ScrapeEvent, ChargeEvent, GoreEvent])
        lost = self.player.stats.max_hp - self.player.hp
        self.assertTrue(STATS["boar"].damage[0] <= lost <= STATS["boar"].damage[1])
        self.assertGreaterEqual(distance(self.unit.position, self.player.position), 1)

    def test_a_step_aside_is_enough_in_every_direction(self) -> None:
        for dx, dy, step in ((3, 0, (0, 1)), (0, -3, (1, 0)), (3, 3, (1, 0)), (4, 1, (0, 1)), (-2, 4, (1, 0)), (1, 0, (0, 1))):
            with self.subTest(place=(dx, dy)):
                self.setUp()
                self.hit()
                self.unit.position = HOME
                x, y = HOME[0] + dx, HOME[1] + dy
                self.player.position = (x, y)
                self.run_time(5, until=ChargeEvent)
                self.player.position = (x + step[0], y + step[1])
                events = self.run_time(5, until=DazeEvent)
                self.assertIsInstance(events[-1], DazeEvent)
                self.assertEqual(self.player.hp, self.player.stats.max_hp)
                self.assertEqual(self.unit.position, events[-1].position)
                self.assertFalse([e for e in self.run_time(2) if isinstance(e, ScrapeEvent)])  # dizzy

    def test_the_line_goes_through_the_one_who_stands(self) -> None:
        """And a step straight to the side is always out of it."""
        start = (20, 33)
        for dx in range(-6, 7):
            for dy in range(-6, 7):
                target = (start[0] + dx, start[1] + dy)
                end = charge_end(start, target)
                if not end or not 1 <= distance(start, target) <= 6:
                    continue
                off = distance_to_line(target, start, end)
                aside = [(target[0] + x, target[1] + y) for x in (-1, 0, 1) for y in (-1, 0, 1)]
                for kind, places in (("boar", 4), ("boar_leader", 2)):
                    half_width = CHARGING[kind].half_width
                    self.assertLess(off, half_width, target)
                    safe = [tile for tile in aside if distance_to_line(tile, start, end) > half_width]
                    self.assertGreaterEqual(len(safe), places, (kind, target))

    def test_others_are_safe(self) -> None:
        other = self.add_player("Ona", (HOME[0] + 2, HOME[1]))  # right behind the one who fights
        self.hit()
        self.player.position = (HOME[0] + 3, HOME[1])
        self.run_time(5, until=GoreEvent)
        self.assertEqual(other.hp, other.stats.max_hp)
        self.assertLess(self.player.hp, self.player.stats.max_hp)

    def test_it_goes_home_when_the_fight_is_over(self) -> None:
        self.hit()
        self.run_time(3)
        self.player.position = SPAWN_TILE
        self.run_time(40)
        self.assertFalse(self.boar.is_angry or self.unit.hit_by)
        self.assertLessEqual(distance(self.unit.position, HOME), 2.5)
        self.assertEqual(self.unit.hp, self.unit.stats.max_hp)

    def test_it_forgets_whoever_fell(self) -> None:
        self.hit()
        self.player.hp = 0
        self.player.respawn_at = self.now + 3
        self.run_time(5)
        self.player.position = (HOME[0] + 1, HOME[1])
        self.assertFalse([e for e in self.run_time(8) if isinstance(e, ScrapeEvent)])

    def test_it_does_not_run_through_things(self) -> None:
        self.assertIsNone(charge_end((9, 20), (9, 26)))  # the heavy stone is between them
        x, y = charge_end((9, 28), (9, 25))
        self.assertEqual((x, y), (9, 24))  # stops in front of the stone
        self.assertEqual(charge_end((3, 30), (1, 30)), (0, 30))  # and at the edge of the island
        self.assertIsNone(charge_end((5, 5), (5, 5)))
        for start in random.sample(FREE_TILES, 40):
            for target in random.sample(FREE_TILES, 40):
                end = charge_end(start, target)
                self.assertTrue(end is None or end in FREE_TILES)
                self.assertNotEqual(end, start)

    def test_someone_in_the_same_place_does_not_confuse_it(self) -> None:
        self.hit()
        for _ in range(30):
            self.player.position = self.unit.position
            self.run_time(0.5)
        self.assertTrue(self.unit.is_alive)


class HerdTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(3)
        self.world = World()
        self.herd = Herd(self.world)
        self.now = 100.0

    def add_player(self, stage="growing", name="Jonas"):
        return self.world.add_player(Profile(name), quest=Quest(stage))

    def run_time(self, seconds):
        winners = []
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            winners += self.herd.think(self.now)
        return winners

    def test_homes_are_good(self) -> None:
        for home in HOMES:
            self.assertIn(home, FREE_TILES)
            self.assertTrue(find_path(SPAWN_TILE, home))
            self.assertGreater(distance(home, AITHRA_TILE), 9)
            for tile in HAY_TILES:
                self.assertGreater(distance(home, tile), 5)
            self.assertTrue(all(distance(home, other) >= 4 for other in HOMES if other != home))

    def test_they_come_only_when_the_story_needs_them(self) -> None:
        for stage in ("new", "raking", "done", "told", "tried"):
            player = self.add_player(stage)
            self.run_time(1)
            self.assertFalse(self.herd.boars, stage)
            self.world.remove(player.id)
        player = self.add_player()
        self.run_time(1)
        self.assertEqual(len(self.herd.boars), HERD_SIZE)
        self.assertEqual(len({boar.unit.home for boar in self.herd.boars}), HERD_SIZE)
        self.world.remove(player.id)
        self.run_time(1)
        self.assertFalse(self.world.units)

    def kill(self, *players):
        unit = self.herd.boars[0].unit
        damage = unit.hp // len(players)
        for player in players:
            self.world._wound(unit, player, damage, self.now)
        self.world._wound(unit, players[0], unit.hp, self.now)
        return unit

    def test_the_reward_and_the_next_one(self) -> None:
        first, second, third = self.add_player(), self.add_player(name="Ona"), self.add_player("raked", "Petras")
        self.run_time(1)
        unit = self.kill(first, second)
        winners = self.run_time(0.1)
        self.assertEqual({w.id for w in winners}, {first.id, second.id})
        self.assertEqual((first.xp, second.xp, third.xp), (BOAR_XP, BOAR_XP, 0))
        self.assertFalse(self.run_time(5))  # only once
        self.assertIn(unit.id, self.world.units)
        self.run_time(RETURN_TIME)
        self.assertNotIn(unit.id, self.world.units)
        self.assertEqual(len(self.herd.boars), HERD_SIZE)

    def test_nobody_sees_how_they_appear(self) -> None:
        player = self.add_player()
        player.position = HOMES[0]
        self.run_time(1)
        self.assertTrue(self.herd.boars)
        for boar in self.herd.boars:
            self.assertGreater(distance(boar.unit.position, player.position), OUT_OF_SIGHT - 3)

    def test_they_come_even_if_players_are_everywhere(self) -> None:
        for i, home in enumerate(HOMES):
            self.add_player(name=f"Jonas{i}").position = home
        self.run_time(5)
        self.assertFalse(self.herd.boars)
        self.run_time(PATIENCE)
        self.assertEqual(len(self.herd.boars), HERD_SIZE)


class SeenBoarTest(unittest.TestCase):
    """What the client shows."""

    def setUp(self) -> None:
        self.state = GameState()
        self.boar, self.player = BeastUnit((10, 30), kind="boar"), SeenUnit((13, 30))
        self.state.client_id = "me"
        self.state.units = {"b": self.boar, "me": self.player}

    def tell(self, kind, **more) -> None:
        self.state.apply_message({"type": kind, "id": "b", **more})

    def run_time(self, seconds) -> None:
        for _ in range(round(seconds * 60)):
            self.boar.update(1 / 60)

    def test_a_boar_is_not_a_cyclops(self) -> None:
        self.assertIsNone(self.state.boss)
        self.assertIsNone(self.state.foe)
        self.assertTrue(self.state.is_sea_calm)
        self.assertEqual(self.state.living_boars, [self.boar])

    def test_miss(self) -> None:
        self.tell("scrape", target_id="me")
        self.tell("charge", end=(16, 30))
        self.assertTrue(self.boar.threatens((13, 30)))
        self.assertFalse(self.boar.threatens((13, 31)) or self.boar.threatens((8, 30)))
        self.run_time(CHARGING["boar"].warning - 0.1)
        self.assertEqual(self.boar.position, (10, 30))
        self.run_time(0.6)
        self.assertTrue(self.boar.is_charging)
        self.tell("daze", position=(16, 30))  # the server is a little ahead
        self.assertEqual(self.boar.dazes_made, 0)
        self.run_time(0.6)
        self.assertEqual((self.boar.position, self.boar.dazes_made, self.boar.line), ((16, 30), 1, None))

    def test_hit(self) -> None:
        self.tell("charge", end=(16, 30))
        self.run_time(CHARGING["boar"].warning + 0.3)
        self.tell("gore", target_id="me", position=(12, 30))
        self.assertIsNone(self.boar.line)
        self.run_time(1)
        self.assertEqual((self.boar.position, self.boar.gores_made), ((12, 30), 1))

    def test_walking_and_dying(self) -> None:
        self.tell("move", position=(11, 30), gait="run")
        self.assertEqual(self.boar.stats.speed, GAITS["boar"]["run"])
        self.run_time(0.4)
        self.assertEqual(self.boar.position, (11, 30))
        self.tell("charge", end=(16, 30))
        self.tell("hp", hp=0)
        self.run_time(1)
        self.assertEqual((self.boar.position, self.boar.line), ((11, 30), None))


if __name__ == "__main__":
    unittest.main()

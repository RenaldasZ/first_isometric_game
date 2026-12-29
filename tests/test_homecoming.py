import unittest

from client.core.state import GameState
from server.homecoming import DUSK_LASTS, LOOKS_AROUND_FOR, NIGHT_LASTS, PLACES, Homecoming
from server.messages import InitEvent
from server.world import World
from shared.cave import CAVE_SPAWN
from shared.homecoming import FIREWOOD, HIS_TILE, LANE, ROLL_TIME, SETS_OFF, STAGES, STONE_TILE
from shared.places import CAVE
from shared.profile import Profile
from shared.quests import Quest
from shared.units import STATS, distance
from shared.world import tiles_of
from tests.test_cave import reachable

INSIDE = Quest("returned", place="cave", lycaon="told", icarus="seen", has_seen_cave=True)


class HomecomingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(CAVE)
        self.homecoming = Homecoming(self.world)
        self.now = 100.0
        self.states: list[GameState] = []

    def enter(self, name: str = "Jonas"):
        """A player comes through the opening. Returns the player and what their client sees."""
        player = self.world.add_player(Profile(name), quest=INSIDE, door=CAVE.door)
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
        self.assertAlmostEqual(self.run_until("dawn"), NIGHT_LASTS, delta=0.2)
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
        for stage in ("dusk", "flock", "shut", "home", "open"):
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

    def test_nobody_can_hurt_him(self) -> None:
        player, state = self.enter()
        self.run_until("home")
        giant = self.kinds("polyphemus")[0]
        player.position = (HIS_TILE[0], HIS_TILE[1] + 2)
        self.assertLessEqual(distance(player.position, giant.position), STATS["player"].reach)
        self.assertFalse(self.world.attack(player, giant.id, self.now))
        self.assertEqual(state.living_enemies, {})


if __name__ == "__main__":
    unittest.main()

import random
import unittest

from client.core.input import MoveControls
from client.core.sheep_unit import SheepUnit
from client.core.state import GameState
from server.flock import APART, FROM_DOOR, HOMES, ROAMS, Flock
from server.messages import InitEvent
from server.world import World
from shared.forest import CAVE_DOOR, MEADOW
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import Quest
from shared.units import STATS, distance

QUEST = Quest("returned", place="forest", lesson="learned")


class FlockTest(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(3)
        self.world = World(FOREST)
        self.flock = Flock(self.world)
        self.now = 100.0
        self.world.take_events()

    def add_player(self, name, tile):
        player = self.world.add_player(Profile(name), quest=QUEST)
        player.position = tile
        return player

    def run_time(self, seconds):
        """Yields the events of every moment when something has happened."""
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.flock.think(self.now)
            events = self.world.take_events()
            if events:
                yield events

    def assert_all_apart(self):
        bodies = [sheep.unit.body for sheep in self.flock.sheep]
        for i, body in enumerate(bodies):
            self.assertTrue(all(FOREST.is_free(tile) for tile in body))
            self.assertGreaterEqual(min(distance(tile, CAVE_DOOR) for tile in body), FROM_DOOR)
            for other in bodies[:i]:
                self.assertGreaterEqual(min(distance(a, b) for a in body for b in other), APART)

    def test_they_start_apart(self):
        self.assert_all_apart()

    def test_they_walk_in_the_meadow_and_never_touch_each_other(self):
        walked = set()
        for events in self.run_time(1200):
            walked |= {event.id for event in events}
            self.assert_all_apart()
        self.assertEqual(walked, {sheep.unit.id for sheep in self.flock.sheep})
        for sheep in self.flock.sheep:
            self.assertLessEqual(distance(sheep.unit.position, MEADOW), ROAMS)

    def test_they_stand_more_than_they_walk(self):
        steps = sum(len(events) for events in self.run_time(1200))
        walking = steps * 1.2 / STATS["sheep"].speed / (1200 * len(HOMES))
        self.assertTrue(0.1 < walking < 0.5, walking)

    def test_a_sheep_does_not_come_to_a_player(self):
        player = self.add_player("Jonas", (47, 13))
        for _ in self.run_time(1200):
            for sheep in self.flock.sheep:
                self.assertGreaterEqual(min(distance(tile, player.position) for tile in sheep.unit.body), APART)

    def test_players_cannot_walk_through_a_sheep(self):
        sheep = self.flock.sheep[1].unit  # looks to the right
        x, y = sheep.position
        player = self.add_player("Jonas", (x + 1, y + 1))
        self.assertFalse(self.world.move(player, "up"))  # its head
        self.assertFalse(self.world.move(player, "up_left"))
        self.assertTrue(self.world.move(player, "right"))
        self.assertTrue(self.world.move(player, "up"))

    def test_a_player_can_always_get_away(self):
        """Even if a sheep has stepped on the same place at the same moment."""
        sheep = self.flock.sheep[1].unit
        player = self.add_player("Jonas", sheep.position)
        self.assertTrue(self.world.move(player, "up"))

    def test_nobody_can_hurt_them(self):
        sheep = self.flock.sheep[1].unit
        player = self.add_player("Jonas", (sheep.position[0], sheep.position[1] + 1))
        self.assertTrue(player.is_armed)
        self.assertFalse(self.world.attack(player, sheep.id, self.now))
        self.assertTrue(self.world.use_skill(player, 0, (0, -1), self.now))
        for _ in self.run_time(5):
            pass
        self.assertEqual(sheep.hp, sheep.stats.max_hp)

    # --- What the clients see ---

    def seen_by(self, player):
        state = GameState()
        init = InitEvent(
            client_id=player.id, units={u.id: u.info() for u in self.world.units.values()}, quest=player.quest, xp=0
        )
        state.apply_message(init.model_dump(mode="json"))
        return state

    def test_all_players_see_them_in_the_same_places(self):
        jonas = self.seen_by(self.add_player("Jonas", (47, 21)))
        states = [jonas]
        for number, events in enumerate(self.run_time(300)):
            for state in states:
                for event in events:
                    state.apply_message(event.model_dump(mode="json"))
            if number == 5:
                states.append(self.seen_by(self.add_player("Ona", (49, 21))))  # comes later
                self.world.take_events()
        for state in states:
            for sheep in self.flock.sheep:
                seen = state.units[sheep.unit.id]
                self.assertIsInstance(seen, SheepUnit)
                self.assertEqual((seen.tile, seen.body), (sheep.unit.position, sheep.unit.body))

    def test_they_are_not_enemies(self):
        state = self.seen_by(self.add_player("Jonas", (47, 21)))
        self.assertEqual(state.living_enemies, {})

    def test_a_clicked_way_goes_around_a_sheep_that_has_just_come(self):
        player = self.add_player("Jonas", (43, 14))
        state = self.seen_by(player)
        controls = MoveControls()
        controls.blocked = FOREST.blocked  # as if there were no sheep
        controls.go_to((48, 14), state.player)
        sheep = next(unit for unit in state.units.values() if unit.kind == "sheep")
        sheep.walk_to((46, 14), "up")
        for _ in range(20):
            controls.blocked = state.blocked
            direction = controls.next_step(state.player, (0, 0), None)
            if direction:
                state.predict_move(direction)
                self.assertNotIn(state.player.tile, sheep.body)
                state.player.update(1.0)
        self.assertEqual(state.player.tile, (48, 14))


if __name__ == "__main__":
    unittest.main()

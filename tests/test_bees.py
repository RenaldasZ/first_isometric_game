import unittest
from dataclasses import replace

from client.core.state import GameState
from server.bees import Bees
from server.messages import CalmEvent, HpEvent, StingEvent, WaxEvent
from server.pack import Pack
from server.world import World
from shared.bees import GATHERING_TIME, STING_DAMAGE, SPEED, Swarm, is_saved_by_water
from shared.forest import BEE_TREE, BOULDERS, CLEARING, FOREST_TREES, PATHS, WAX_TILE, distance_to_line
from shared.levels import WAX_XP
from shared.pathfinding import find_path
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import WAX_TIME, Quest
from shared.units import STATS, distance

SEEKING = Quest(
    "returned", place="forest", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="told", wolves_beaten=4,
    lycaon="told", icarus="feathered", feathers=(True,) * 5,
)
STEP = 0.05
CLEAR_OF_BEES = (34, 31)
BY_WATER = next((x, y) for x in range(10, 30) for y in range(15, 30) if (x, y) not in FOREST.blocked and is_saved_by_water((x, y)))


class BeesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(FOREST)
        self.bees = Bees(self.world)
        self.player = self.world.add_player(Profile("Jonas"), quest=SEEKING)
        self.player.position = WAX_TILE
        self.now = 100.0
        self.world.take_events()

    def wait(self, seconds: float) -> list:
        for _ in range(round(seconds / STEP)):
            self.now += STEP
            self.world.tick(self.now)
            self.bees.think(self.now)
        return self.world.take_events()

    def take(self) -> None:
        self.assertTrue(self.world.take_wax(self.player, self.now))
        self.bees.think(self.now)

    def test_the_tree_can_be_reached(self) -> None:
        self.assertIn(BEE_TREE, FOREST.blocked)
        self.assertGreaterEqual(min(distance(BEE_TREE, thing) for thing in (*FOREST_TREES, *BOULDERS)), 2)
        self.assertLess(distance_to_line(PATHS[1], BEE_TREE[0] + 0.5, BEE_TREE[1] + 0.5), 4.5)
        self.assertTrue(find_path((int(CLEARING[0]), int(CLEARING[1])), WAX_TILE, FOREST.blocked))

    def test_wax_is_taken_once(self) -> None:
        self.take()
        self.assertTrue(self.player.quest.brings_wax)
        self.assertEqual(self.player.xp, WAX_XP)
        self.assertEqual(sum(isinstance(e, WaxEvent) for e in self.world.take_events()), 1)
        self.assertFalse(self.world.take_wax(self.player, self.now + 60))

    def test_who_can_take_it(self) -> None:
        self.player.quest = replace(SEEKING, icarus="met")
        self.assertFalse(self.world.take_wax(self.player, self.now))
        self.player.quest = SEEKING
        self.player.position = WAX_TILE[0] + 1, WAX_TILE[1]
        self.assertFalse(self.world.take_wax(self.player, self.now))

    def test_they_sting_whoever_stands(self) -> None:
        self.take()
        self.assertFalse(any(isinstance(e, StingEvent) for e in self.wait(WAX_TIME)))  # the hands are still in the tree
        events = self.wait(GATHERING_TIME + 3.2)
        stings = [e for e in events if isinstance(e, StingEvent)]
        self.assertIn(len(stings), (3, 4))
        lost = self.player.stats.max_hp - self.player.hp
        self.assertTrue(len(stings) * STING_DAMAGE[0] <= lost <= len(stings) * STING_DAMAGE[1])
        for event, after in zip(events, events[1:]):
            if isinstance(event, StingEvent):
                self.assertIsInstance(after, HpEvent)

    def test_water_saves(self) -> None:
        self.take()
        self.wait(WAX_TIME + 1)
        self.player.position = BY_WATER
        self.assertTrue(any(isinstance(e, CalmEvent) for e in self.wait(0.2)))
        self.assertFalse(any(isinstance(e, StingEvent) for e in self.wait(6)))
        self.assertTrue(self.player.quest.has_wax)

    def test_they_forget_whoever_dies_or_leaves(self) -> None:
        self.take()
        self.wait(WAX_TIME)
        self.player.hp = 1
        self.wait(3)
        self.assertEqual(self.bees.chases, [])
        self.assertFalse(self.player.is_alive)
        self.wait(4)
        self.assertTrue(self.player.is_alive)
        self.assertTrue(self.player.quest.has_wax)
        self.player.quest, self.player.position = SEEKING, WAX_TILE
        self.take()
        self.world.remove(self.player.id)
        self.wait(1)
        self.assertEqual(self.bees.chases, [])

    def test_a_runner_reaches_the_stream(self) -> None:
        """They are faster, so some stings are sure, but nobody healthy dies."""
        self.take()
        self.wait(WAX_TIME)
        way = find_path(WAX_TILE, BY_WATER, FOREST.blocked)
        stings, speed = 0, STATS["player"].speed
        self.assertGreater(SPEED, speed)
        for direction in way:
            before = self.player.position
            self.world.move(self.player, direction)
            stings += sum(isinstance(e, StingEvent) for e in self.wait(distance(before, self.player.position) / speed))
        self.assertTrue(is_saved_by_water(self.player.position))
        self.assertTrue(1 <= stings <= 6, stings)
        self.assertEqual(self.bees.chases, [])

    def test_wolves_do_not_come_to_the_tree(self) -> None:
        pack = Pack(self.world)
        self.player.position = FOREST.spawn  # wolves never appear before somebody's eyes
        pack.think(self.now)
        self.player.position = WAX_TILE
        self.assertEqual(len(pack.wolves), 4)
        pack.wolves[0].unit.position = WAX_TILE[0] + 3, WAX_TILE[1]
        self.assertFalse(pack._is_foe(self.player))
        self.player.position = WAX_TILE[0] + 1, WAX_TILE[1] + 2
        self.assertFalse(pack._is_foe(self.player))
        self.player.position = CLEAR_OF_BEES
        self.assertTrue(pack._is_foe(self.player))
        self.world.chased_by_bees = {self.player.id}
        self.assertFalse(pack._is_foe(self.player))
        pack.wolves[0].unit.hit_by.add(self.player.id)  # but nobody may hit them for free
        self.assertTrue(pack._is_foe(self.player))

    def test_the_client_moves_the_same_swarm(self) -> None:
        state = GameState()
        me = {"kind": "player", "position": list(WAX_TILE), "direction": "down", "hp": 100, "weapon": "trident"}
        quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False, "place": "forest", "icarus": "feathered", "has_wax": True}
        state.apply_message({"type": "init", "client_id": "a", "units": {"a": me}, "quest": quest, "xp": 0})
        self.assertTrue(state.quest.brings_wax)
        state.apply_message({"type": "wax", "id": "a"})
        self.assertTrue(state.is_chased_by_bees)
        self.assertEqual(state.swarms["a"], Swarm(WAX_TIME + GATHERING_TIME))
        state.apply_message({"type": "sting", "id": "a"})
        self.assertEqual(state.player.stings_made, 1)
        state.apply_message({"type": "spawn", "id": "b", **me})
        state.apply_message({"type": "wax", "id": "b"})
        self.assertEqual((state.units["b"].gathers_made, state.units["b"].gathered), (1, "wax"))  # others are seen too
        state.apply_message({"type": "calm", "id": "a"})
        self.assertIn("b", state.swarms)
        self.assertFalse(state.is_chased_by_bees)


if __name__ == "__main__":
    unittest.main()

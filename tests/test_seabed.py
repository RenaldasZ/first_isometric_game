"""Diving from the shore of Crete, and the bottom of the sea with the palace of Poseidon."""
import unittest
from dataclasses import replace

from client.story.tasks import task_text
from client.world.crete_ground import crete_height
from client.world.terrain import WATER_LEVEL
from server.world import World
from shared.crete import DIVE_TILE, SHORE
from shared.places import CRETE, SEABED
from shared.profile import Profile
from shared.quests import Quest
from shared.seabed import GATE_TILE, PLATFORM, RISE_TILE, STEPS_FROM, STEPS_TO, seabed_height
from shared.world import DIRECTIONS, GRID_HEIGHT, neighbor

HAS_MET_MINOS = Quest("returned", place="crete", has_seen_cave=True, knows_father=True, icarus="departed", crete="told", has_met_minos=True)


class SeabedMapTest(unittest.TestCase):
    def test_everywhere_can_be_reached(self) -> None:
        seen, waiting = {RISE_TILE}, [RISE_TILE]
        while waiting:
            tile = waiting.pop()
            near = {neighbor(tile, direction, SEABED.blocked) for direction in DIRECTIONS} - {None} - seen
            seen |= near
            waiting += near
        self.assertEqual(seen, {(x, y) for x in range(SEABED.width) for y in range(GRID_HEIGHT)} - SEABED.blocked)
        self.assertTrue({GATE_TILE, SEABED.spawn} <= seen)

    def test_steps_lead_to_the_palace(self) -> None:
        x = GATE_TILE[0] + 0.5
        self.assertEqual((seabed_height(x, STEPS_FROM), seabed_height(x, STEPS_TO)), (0, PLATFORM))

    def test_nobody_walks_through_the_side_of_the_platform(self) -> None:
        for x, y in {(x, y) for x in range(SEABED.width - 1) for y in range(GRID_HEIGHT)} - SEABED.blocked:
            if (x + 1, y) not in SEABED.blocked:
                self.assertEqual(seabed_height(x + 0.5, y + 0.5), seabed_height(x + 1.5, y + 0.5))

    def test_the_sea_closes_over_the_head(self) -> None:
        self.assertLess(crete_height(DIVE_TILE[0] + 0.5, -SHORE - 5), WATER_LEVEL - 1.9)


class DiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(CRETE)

    def _diver(self, quest: Quest, tile=DIVE_TILE):
        player = self.world.add_player(Profile("Jonas"), quest=quest)
        player.position = tile
        return player

    def test_nobody_dives_before_the_ring_is_there(self) -> None:
        self.assertFalse(self.world.dive(self._diver(replace(HAS_MET_MINOS, has_met_minos=False))))

    def test_only_from_the_shore(self) -> None:
        self.assertFalse(self.world.dive(self._diver(HAS_MET_MINOS, CRETE.spawn)))

    def test_down_and_up(self) -> None:
        player = self._diver(HAS_MET_MINOS)
        self.assertTrue(self.world.dive(player))
        self.assertEqual(player.quest.place, "seabed")
        self.assertNotIn(player.id, self.world.units)
        bottom = World(SEABED)
        diver = bottom.add_player(Profile("Ona"), quest=player.quest, door=SEABED.dive)
        self.assertEqual((diver.position, diver.direction), (RISE_TILE, "up"))
        self.assertTrue(bottom.dive(diver))
        self.assertEqual(diver.quest, HAS_MET_MINOS)

    def test_the_way_up_is_never_closed(self) -> None:
        quest = Quest("returned", place="seabed")
        self.assertEqual(quest.after_diving("crete").place, "crete")

    def test_there_is_no_door(self) -> None:
        diver = World(SEABED).add_player(Profile("Ona"), quest=replace(HAS_MET_MINOS, place="seabed"))
        diver.position = RISE_TILE
        self.assertFalse(World(SEABED).pass_door(diver))

    def test_the_task(self) -> None:
        self.assertEqual(task_text(replace(HAS_MET_MINOS, place="seabed"), 6, False, False), "Apsižvalgyk jūros dugne")


if __name__ == "__main__":
    unittest.main()

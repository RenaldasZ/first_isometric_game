"""Diving from the shore of Crete, and the bottom of the sea with the palace of Poseidon."""
import json
import unittest
from dataclasses import asdict, replace
from math import hypot
from unittest.mock import patch

from ursina import Entity, time

from client.core.state import GameState
from client.story.tasks import task_text
from client.world.crete_ground import crete_height
from client.world.dolphins import Dolphins
from client.world.terrain import WATER_LEVEL
from server.world import World
from shared.crete import DIVE_TILE, SHORE
from shared.places import CRETE, SEABED, THRONE_HALL
from shared.profile import Profile
from shared.quests import Quest, can_talk, who_listens
from shared.seabed import AMPHITRITE_TILE, PLATFORM, POSEIDON_TILE, RISE_TILE, STEPS_FROM, STEPS_TO, seabed_height
from shared.throne_hall import MINOS_TILE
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
        self.assertIn(SEABED.spawn, seen)
        self.assertTrue({AMPHITRITE_TILE, POSEIDON_TILE} <= SEABED.blocked)

    def test_steps_lead_to_the_palace(self) -> None:
        x = POSEIDON_TILE[0] + 0.5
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
        for ring, place, words in (
            ("none", "seabed", "Sek paskui delfinus"), ("given", "seabed", "Pasikalbėk su Poseidonu"),
            ("given", "crete", "Nerk į jūrą šalia valties"), ("heard", "seabed", "Išnirk ir grąžink žiedą Minui"),
            ("heard", "crete", "Grąžink žiedą Minui"), ("heard", "throne", "Grąžink žiedą Minui"), ("returned", "throne", "Eik į vidinį rūmų kiemą"),
        ):
            self.assertEqual(task_text(replace(HAS_MET_MINOS, place=place, ring=ring), 6, False, False), words)


class DolphinTest(unittest.TestCase):
    def test_they_lead_and_stay_over_the_sand(self) -> None:
        dolphins = Dolphins(Entity())
        with patch.object(time, "dt", 1 / 30):
            for _ in range(30 * 40):
                dolphins.refresh((19, 28), leads_to=AMPHITRITE_TILE)
                for dolphin in dolphins.all:
                    self.assertGreater(dolphin.y, 0.5)
                    self.assertLess(hypot(dolphin.x - 19.5, -dolphin.z - 28.5), 9)
            middle = sum(-dolphin.z for dolphin in dolphins.all) / len(dolphins.all)
            self.assertLess(middle, 28.5)  # nearer to the palace than the player


class RingTest(unittest.TestCase):
    """The way of the ring: from Amphitrite to the player, and back to Minos."""

    def _talk(self, place, tile, quest: Quest) -> Quest:
        world = World(place)
        player = world.add_player(Profile("Ona"), quest=replace(quest, place=place.name))
        player.position = tile
        world.talk(player)
        return player.quest

    def test_the_whole_way(self) -> None:
        by_her = AMPHITRITE_TILE[0], AMPHITRITE_TILE[1] + 2
        quest = self._talk(SEABED, by_her, HAS_MET_MINOS)
        self.assertEqual(quest.ring, "given")
        self.assertEqual(who_listens(by_her, quest), "poseidon")  # he comes out, and the player does not have to go anywhere
        quest = self._talk(SEABED, by_her, quest)
        self.assertEqual(quest.ring, "heard")
        self.assertEqual(self._talk(SEABED, by_her, quest).ring, "heard")
        quest = self._talk(THRONE_HALL, (MINOS_TILE[0], MINOS_TILE[1] + 2), quest)
        self.assertEqual(quest.ring, "returned")
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(quest)))), quest)

    def test_poseidon_hears_from_every_place_near_his_wife(self) -> None:
        quest = replace(HAS_MET_MINOS, place="seabed")
        for tile in {(x, y) for x in range(SEABED.width) for y in range(GRID_HEIGHT)} - SEABED.blocked:
            if can_talk(tile, "amphitrite", quest):
                self.assertTrue(can_talk(tile, "poseidon", replace(quest, ring="given")))

    def test_nobody_talks_with_poseidon_before_he_comes(self) -> None:
        self.assertIsNone(who_listens((POSEIDON_TILE[0] + 1, POSEIDON_TILE[1] - 1), replace(HAS_MET_MINOS, place="seabed")))

    def test_minos_does_not_get_the_ring_too_early(self) -> None:
        for ring in ("none", "given"):
            quest = replace(HAS_MET_MINOS, ring=ring)
            self.assertEqual(self._talk(THRONE_HALL, (MINOS_TILE[0], MINOS_TILE[1] + 2), quest).ring, ring)


if __name__ == "__main__":
    unittest.main()

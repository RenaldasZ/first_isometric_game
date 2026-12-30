"""The yard in the middle of the palace and the first talk with Ariadne."""
import json
import unittest
from dataclasses import asdict, replace

from client.core.state import GameState
from client.scenes.game_scene import DOORS
from client.story.tasks import task_text
from server.world import World
from shared.bull_yard import ARIADNE_TILE, LABYRINTH_DOOR, SAND, YARD_DOOR
from shared.places import PLACES, THRONE_HALL, YARD
from shared.profile import Profile
from shared.quests import Quest
from shared.throne_hall import HALL_DOOR, YARD_WAY
from shared.world import tiles_of

RING_RETURNED = Quest(
    "returned", place="throne", has_met_heracles=True, icarus="departed", knows_father=True, crete="told", has_met_minos=True, ring="returned",
)


class BullYardTest(unittest.TestCase):
    def _in_hall(self, quest: Quest):
        hall = World(THRONE_HALL)
        player = hall.add_player(Profile("Jonas"), quest=quest)
        player.position = YARD_WAY
        return hall, player

    def test_the_door_opens_when_the_ring_is_back(self) -> None:
        for ring in ("none", "given", "heard"):
            hall, player = self._in_hall(replace(RING_RETURNED, ring=ring))
            self.assertFalse(hall.pass_door(player))
        hall, player = self._in_hall(RING_RETURNED)
        self.assertTrue(hall.pass_door(player))
        self.assertEqual(player.quest.place, "yard")

    def test_the_hall_has_two_doors(self) -> None:
        hall, player = self._in_hall(RING_RETURNED)
        player.position = HALL_DOOR
        self.assertTrue(hall.pass_door(player))
        self.assertEqual(player.quest.place, "crete")
        self.assertIsNone(THRONE_HALL.door_by((20, 20)))

    def test_who_comes_back_stands_by_the_same_door(self) -> None:
        for came_from, tile in (("yard", YARD_WAY), ("crete", HALL_DOOR)):
            player = World(THRONE_HALL).add_player(Profile("Ona"), quest=RING_RETURNED, door=THRONE_HALL.way_from(came_from))
            self.assertEqual(player.position, tile)
        self.assertIsNone(PLACES["island"].way_from("forest"))  # by boat

    def test_ariadne_talks(self) -> None:
        yard = World(YARD)
        player = yard.add_player(Profile("Ona"), quest=replace(RING_RETURNED, place="yard"))
        self.assertFalse(yard.talk(player))  # too far
        player.position = ARIADNE_TILE[0], ARIADNE_TILE[1] + 1
        self.assertTrue(yard.talk(player))
        self.assertTrue(player.quest.has_met_ariadne)
        self.assertFalse(yard.talk(player))
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(player.quest)))), player.quest)

    def test_an_older_character_has_not_met_her(self) -> None:
        saved = asdict(RING_RETURNED)
        del saved["leap"]
        self.assertFalse(GameState._read_quest(json.loads(json.dumps(saved))).has_met_ariadne)

    def test_she_gives_the_thread_once(self) -> None:
        learns = replace(RING_RETURNED, leap="told", leaps=2)
        self.assertEqual(learns.after_talk(speaker="ariadne"), learns)
        learned = learns.after_leap()
        self.assertTrue(learned.awaits_thread)
        given = learned.after_talk(speaker="ariadne")
        self.assertTrue(given.has_thread)
        self.assertFalse(given.awaits_thread)
        self.assertEqual(given.after_talk(speaker="ariadne"), given)
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(given)))), given)

    def test_daedalus_talks_when_the_player_has_the_thread(self) -> None:
        yard = World(YARD)
        player = yard.add_player(Profile("Ona"), quest=replace(RING_RETURNED, place="yard", leap="learned", leaps=3))
        player.position = LABYRINTH_DOOR[0] + 1, LABYRINTH_DOOR[1]
        self.assertFalse(yard.talk(player))
        self.assertFalse(player.quest.has_met_daedalus)
        player.quest = replace(player.quest, has_thread=True)
        self.assertTrue(yard.talk(player))
        self.assertTrue(player.quest.has_met_daedalus)
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(player.quest)))), player.quest)

    def test_the_grate_can_be_reached(self) -> None:
        self.assertFalse(tiles_of(LABYRINTH_DOOR) & YARD.blocked)

    def test_an_older_character_has_not_met_daedalus(self) -> None:
        saved = asdict(replace(RING_RETURNED, has_thread=True))
        del saved["has_met_daedalus"]
        self.assertFalse(GameState._read_quest(json.loads(json.dumps(saved))).has_met_daedalus)

    def test_nothing_stands_on_the_sand(self) -> None:
        self.assertFalse(tiles_of(SAND) & YARD.blocked)

    def test_the_way_out_is_never_closed(self) -> None:
        yard = World(YARD)
        player = yard.add_player(Profile("Ona"), quest=Quest("returned", place="yard"))
        player.position = YARD_DOOR
        self.assertTrue(yard.pass_door(player))
        self.assertEqual(player.quest.place, "throne")

    def test_every_door_can_be_clicked(self) -> None:
        self.assertEqual(set(DOORS), {(place.name, door.leads_to) for place in PLACES.values() for door in place.doors})

    def test_the_task(self) -> None:
        learns = replace(RING_RETURNED, leap="told", leaps=1)
        learned = replace(RING_RETURNED, leap="learned", leaps=3)
        has_thread = replace(learned, has_thread=True)
        for quest, place, words in (
            (RING_RETURNED, "throne", "Eik į vidinį rūmų kiemą"), (RING_RETURNED, "crete", "Grįžk į rūmus"),
            (RING_RETURNED, "seabed", "Išnirk ir grįžk į rūmus"), (RING_RETURNED, "yard", "Pasikalbėk su mergina prie smėlio"),
            (learns, "yard", "Peršok per bėgantį jautį: 1 / 3"), (learns, "throne", "Eik į vidinį rūmų kiemą"),
            (learns, "crete", "Grįžk į rūmus"), (learns, "seabed", "Išnirk ir grįžk į rūmus"),
            (learned, "yard", "Pasikalbėk su Ariadne"), (learned, "throne", "Eik į vidinį rūmų kiemą"),
            (learned, "crete", "Grįžk į rūmus"), (learned, "seabed", "Išnirk ir grįžk į rūmus"),
            (has_thread, "yard", "Eik prie labirinto durų"), (has_thread, "throne", "Eik į vidinį rūmų kiemą"),
            (has_thread, "crete", "Grįžk į rūmus"), (has_thread, "seabed", "Išnirk ir grįžk į rūmus"),
            *((replace(has_thread, has_met_daedalus=True), place, words) for place, words in (
                ("yard", "Eik į labirintą"), ("throne", "Eik į vidinį rūmų kiemą"), ("crete", "Grįžk į rūmus"), ("seabed", "Išnirk ir grįžk į rūmus"),
                ("labyrinth", "Ieškok kelio gilyn"),
            )),
        ):
            self.assertEqual(task_text(replace(quest, place=place), 6, False, False), words)


if __name__ == "__main__":
    unittest.main()

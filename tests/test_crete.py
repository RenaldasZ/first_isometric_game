"""The beginning of the third chapter: the shore of Crete, the hill, the palace and the hall of Minos."""
import json
import unittest
from dataclasses import asdict, replace

from client.core.state import GameState
from client.scenes.ring_throw import THROUGH
from client.story.tasks import task_text
from client.world.crete_ground import crete_height
from client.world.shapes import flat_ground, slope_at, stand_on, to_3d
from client.world.throne_hall import SILL, WINDOW_TOP, WINDOW_WIDTH, WINDOWS
from server.world import World
from shared.crete import CRETE_ICARUS_TILE, HILL, HILL_FOOT, HILL_TOP, PALACE_DOOR, hill_height
from shared.places import CRETE, PLACES, THRONE_HALL, YARD, other_side
from shared.profile import Profile
from shared.quests import Quest, can_talk, place_of
from shared.throne_hall import HALL, HALL_DOOR, MINOS_TILE
from shared.world import DIRECTIONS, GRID_HEIGHT, neighbor

LANDED = Quest(
    "returned", place="crete", has_met_heracles=True, lesson="learned", drills=(3, 3), wolf_hunt="told", wolves_beaten=4, lycaon="told",
    icarus="departed", feathers=(True,) * 5, has_wax=True, has_seen_cave=True, knows_father=True, crete="landed",
)
BY_ICARUS = 20, 29


class CreteMapTest(unittest.TestCase):
    def test_everywhere_can_be_reached(self) -> None:
        for place in (CRETE, THRONE_HALL, YARD):
            seen, waiting = {place.spawn}, [place.spawn]
            while waiting:
                tile = waiting.pop()
                near = {neighbor(tile, direction, place.blocked) for direction in DIRECTIONS} - {None} - seen
                seen |= near
                waiting += near
            self.assertEqual(seen, {(x, y) for x in range(place.width) for y in range(GRID_HEIGHT)} - place.blocked)
            self.assertTrue({door.tile for door in place.doors} <= seen)

    def test_minos_stands_in_the_way(self) -> None:
        self.assertIn(MINOS_TILE, THRONE_HALL.blocked)

    def test_the_hill_rises_evenly(self) -> None:
        heights = [hill_height(HILL_FOOT - i * 0.25) for i in range(int((HILL_FOOT - HILL_TOP) * 4) + 1)]
        self.assertEqual((heights[0], heights[-1]), (0, HILL))
        self.assertTrue(all(low <= high for low, high in zip(heights, heights[1:])))

    def test_everything_stands_on_the_ground(self) -> None:
        x, y = PALACE_DOOR
        try:
            stand_on(lambda x, y: crete_height(x, -y))
            self.assertAlmostEqual(to_3d(x, y).y, HILL, places=2)
            self.assertGreater(slope_at(20.5, (HILL_TOP + HILL_FOOT) / 2), 5)
            with flat_ground():
                self.assertEqual(to_3d(x, y).y, 0)
            self.assertAlmostEqual(to_3d(x, y).y, HILL, places=2)
        finally:
            stand_on(None)
        self.assertEqual(to_3d(x, y).y, 0)


class CreteTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(CRETE)
        self.player = self.world.add_player(Profile("Jonas"), quest=LANDED)

    def test_icarus_talks_by_the_boat(self) -> None:
        self.assertEqual(place_of("icarus", LANDED), CRETE_ICARUS_TILE)
        self.assertFalse(self.world.talk(self.player))  # too far
        self.player.position = BY_ICARUS
        self.assertTrue(can_talk(BY_ICARUS, "icarus", LANDED))
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest.crete, "told")
        self.assertFalse(self.world.talk(self.player))

    def test_minos_talks_once_about_the_ring(self) -> None:
        hall = World(THRONE_HALL)
        player = hall.add_player(Profile("Ona"), quest=replace(LANDED, place="throne", crete="told"))
        player.position = HALL_DOOR
        self.assertFalse(hall.talk(player))  # too far
        player.position = MINOS_TILE[0], MINOS_TILE[1] + 2
        self.assertTrue(hall.talk(player))
        self.assertTrue(player.quest.has_met_minos)
        self.assertFalse(hall.talk(player))
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(player.quest)))), player.quest)

    def test_the_ring_flies_through_a_window(self) -> None:
        middle = WINDOWS[0]
        self.assertEqual(THROUGH.x, HALL[0])
        self.assertTrue(SILL < THROUGH.y < WINDOW_TOP)
        self.assertTrue(0.1 < abs(-THROUGH.z - middle) < WINDOW_WIDTH / 2 - 0.1)  # beside the post in its middle

    def test_into_the_palace_and_out(self) -> None:
        self.player.position = PALACE_DOOR
        self.assertTrue(self.world.pass_door(self.player))
        self.assertEqual(self.player.quest.place, "throne")
        hall = World(THRONE_HALL)
        player = hall.add_player(Profile("Ona"), quest=self.player.quest)
        player.position = HALL_DOOR
        self.assertTrue(hall.pass_door(player))
        self.assertEqual(player.quest.place, "crete")

    def test_the_boat_sails_in_a_circle(self) -> None:
        way = ["forest"]
        for _ in range(3):
            way.append(other_side(way[-1], knows_crete=True))
        self.assertEqual(way, ["forest", "crete", "island", "forest"])

    def test_who_departed_before_crete_was_made_lands_now(self) -> None:
        quest = replace(LANDED, place="forest", crete="none").after_sailing("crete")
        self.assertEqual((quest.place, quest.crete), ("crete", "landed"))

    def test_the_task(self) -> None:
        told = replace(LANDED, crete="told")
        for quest, words in (
            (LANDED, "Pasikalbėk su Ikaru"), (told, "Apžiūrėk rūmus ant kalvos"), (replace(told, place="throne"), "Pasikalbėk su karaliumi"),
            (replace(told, place="throne", has_met_minos=True), "Išeik iš rūmų ir eik prie jūros"), (replace(told, has_met_minos=True), "Nerk į jūrą šalia valties"),
            (replace(told, place="island"), "Plauk valtimi į mišką"),
        ):
            self.assertEqual(task_text(quest, 6, False, False), words)

    def test_every_place_is_known(self) -> None:
        self.assertEqual(set(PLACES), {"island", "forest", "cave", "crete", "throne", "yard", "labyrinth", "seabed"})


if __name__ == "__main__":
    unittest.main()

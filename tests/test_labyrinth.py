"""The labyrinth: its map, its door, the light that walls stop, and the thread."""
import json
import unittest
from dataclasses import asdict, replace

from client.core.state import GameState
from client.scenes.thread_way import ThreadWay
from client.story.tasks import task_text
from client.world.wall_map import DOTS, make_wall_map
from server.world import World
from shared.bull_yard import DAEDALUS_TILE, LABYRINTH_WAY
from shared.labyrinth import DARK_HALL, DEEP_ROOM, DOORWAY, LABYRINTH_BLOCKED, PLAN, THESEUS_PLACE, THESEUS_TILE, WAY_OUT, is_deep, is_wall
from shared.pathfinding import find_path
from shared.places import LABYRINTH, YARD
from shared.profile import Profile
from shared.quests import TALK_DISTANCE, Quest, weapon_of
from shared.units import distance
from shared.world import GRID_HEIGHT, GRID_WIDTH, tiles_of

MAY_GO_IN = Quest(
    "returned", place="yard", has_met_minos=True, ring="returned", leap="learned", leaps=3, has_thread=True, has_met_daedalus=True,
)


def tiles_from(start, blocked) -> dict:
    """Every tile that can be reached, and how many steps away it is."""
    steps, waiting = {start: 0}, [start]
    for x, y in waiting:
        for tile in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if tile not in blocked and tile not in steps:
                steps[tile] = steps[x, y] + 1
                waiting.append(tile)
    return steps


class LabyrinthTest(unittest.TestCase):
    def test_the_plan_fills_the_map(self) -> None:
        self.assertEqual(len(PLAN), GRID_HEIGHT)
        self.assertEqual({len(row) for row in PLAN}, {GRID_WIDTH})

    def test_no_place_is_closed_from_all_sides(self) -> None:
        free = {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT)} - LABYRINTH_BLOCKED
        self.assertEqual(set(tiles_from(WAY_OUT, LABYRINTH_BLOCKED)), free)

    def test_every_way_is_two_tiles_wide(self) -> None:
        for x in range(1, GRID_WIDTH - 1):
            for y in range(1, GRID_HEIGHT - 1):
                if not is_wall(x, y):
                    self.assertFalse(is_wall(x - 1, y) and is_wall(x + 1, y), (x, y))
                    self.assertFalse(is_wall(x, y - 1) and is_wall(x, y + 1), (x, y))

    def test_the_big_rooms_are_far_from_the_door(self) -> None:
        steps = tiles_from(WAY_OUT, LABYRINTH_BLOCKED)
        for room in (DARK_HALL, DEEP_ROOM):
            self.assertGreater(min(steps[tile] for tile in tiles_of(room) if tile in steps), 60)
            self.assertFalse(any(is_wall(*tile) for tile in tiles_of(room)))

    def test_the_deep_room_can_be_reached_without_the_hall(self) -> None:
        x, y, _, _ = DEEP_ROOM
        self.assertTrue(is_deep((x, y)))
        self.assertFalse(is_deep(DARK_HALL[:2]))
        self.assertIn((x, y), tiles_from(WAY_OUT, LABYRINTH_BLOCKED | tiles_of(DARK_HALL)))
        self.assertTrue(find_path(WAY_OUT, (x, y), LABYRINTH_BLOCKED))

    def test_the_door_opens_after_the_talk_with_daedalus(self) -> None:
        self.assertLess(distance(LABYRINTH_WAY, DAEDALUS_TILE), TALK_DISTANCE)
        yard = World(YARD)
        player = yard.add_player(Profile("Ona"), quest=replace(MAY_GO_IN, has_met_daedalus=False))
        player.position = LABYRINTH_WAY
        self.assertFalse(yard.pass_door(player))
        player.quest = MAY_GO_IN
        self.assertTrue(yard.pass_door(player))
        self.assertEqual(player.quest.place, "labyrinth")

    def test_the_way_out_is_never_closed(self) -> None:
        labyrinth = World(LABYRINTH)
        player = labyrinth.add_player(Profile("Ona"), quest=Quest("returned", place="labyrinth"))
        self.assertEqual(player.position, WAY_OUT)
        self.assertTrue(labyrinth.pass_door(player))
        self.assertEqual(player.quest.place, "yard")

    def test_the_hand_is_free_for_the_torch(self) -> None:
        self.assertIsNone(weapon_of(replace(MAY_GO_IN, place="labyrinth"), Profile("Ona")))

    def test_the_task_changes_when_the_depth_is_found(self) -> None:
        quest = replace(MAY_GO_IN, place="labyrinth")
        self.assertEqual(task_text(quest, 6, False, False), "Ieškok kelio gilyn")
        self.assertEqual(task_text(quest, 6, False, False, has_seen_depth=True), "Pasikalbėk su vyru prie sienos")
        for place in ("labyrinth", "yard", "throne", "crete", "seabed"):
            self.assertEqual(task_text(replace(quest, place=place, has_met_theseus=True), 6, False, False), "Tęsinys dar kuriamas")

    def test_theseus_talks_in_the_deep_room(self) -> None:
        labyrinth = World(LABYRINTH)
        player = labyrinth.add_player(Profile("Ona"), quest=replace(MAY_GO_IN, place="labyrinth"))
        self.assertFalse(labyrinth.talk(player))  # too far away
        player.position = THESEUS_TILE[0] - 1, THESEUS_TILE[1] + 1
        self.assertTrue(labyrinth.talk(player))
        self.assertTrue(player.quest.has_met_theseus)
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(asdict(player.quest)))), player.quest)

    def test_nobody_walks_over_theseus(self) -> None:
        self.assertTrue(all(is_deep(tile) for tile in THESEUS_PLACE))
        self.assertTrue(THESEUS_PLACE <= LABYRINTH.blocked)
        self.assertTrue(all(tile in tiles_from(WAY_OUT, LABYRINTH.blocked) for tile in tiles_of(DEEP_ROOM) - THESEUS_PLACE))

    def test_an_older_character_has_not_met_theseus(self) -> None:
        saved = asdict(MAY_GO_IN)
        del saved["has_met_theseus"]
        self.assertFalse(GameState._read_quest(json.loads(json.dumps(saved))).has_met_theseus)

    def test_the_picture_of_walls_agrees_with_the_plan(self) -> None:
        pixels = make_wall_map().getRamImage().getData()
        for y in range(GRID_HEIGHT):
            for x in range(GRID_WIDTH):
                row = GRID_HEIGHT * DOTS - 1 - (y * DOTS + 2)
                self.assertEqual(pixels[row * GRID_WIDTH * DOTS + x * DOTS + 2] < 85, (x, y) in LABYRINTH_BLOCKED - set(DOORWAY), (x, y))


class ThreadTest(unittest.TestCase):
    def test_it_lies_where_the_player_has_walked(self) -> None:
        thread = ThreadWay()
        self.assertIsNone(thread.step(WAY_OUT))
        self.assertIsNone(thread.step((1.5, 19.0)))  # between two tiles
        self.assertEqual(thread.step((2.0, 19.0)), {(1, 19), (2, 19)})
        self.assertEqual(thread.step((2.9, 19.9)), {(2, 19), (3, 20)})

    def test_there_is_one_thread_where_the_player_walks_again(self) -> None:
        thread = ThreadWay()
        for tile in ((2, 19), (3, 19), (2, 19), (3, 19)):
            thread.step(tile)
        self.assertEqual(len(thread.pieces), 2)
        self.assertEqual(thread.last, (3, 19))

    def test_it_is_tied_again_next_time(self) -> None:
        thread = ThreadWay()
        thread.step((2, 19))
        thread.forget()
        self.assertEqual((thread.pieces, thread.last), ([], WAY_OUT))


if __name__ == "__main__":
    unittest.main()

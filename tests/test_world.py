import unittest
from math import ceil

from server.enemy import CYCLOPS_HOME, STROLL_DISTANCE
from server.world import SPAWN_ROWS, SPAWN_SPACING, World
from shared.pathfinding import find_path
from shared.profile import Profile
from shared.world import (
    BLOCKED_TILES, DIRECTION_VECTORS, DIRECTIONS, GRID_HEIGHT, GRID_WIDTH, HOUSE, SPAWN_TILE, TREE_TILE,
    neighbor, tiles_of,
)


class WorldTest(unittest.TestCase):
    def test_every_direction_has_a_vector(self):
        self.assertEqual(set(DIRECTIONS), set(DIRECTION_VECTORS))

    def test_neighbor_stays_on_the_map(self):
        self.assertEqual(neighbor((5, 5), "up_right"), (6, 4))
        self.assertIsNone(neighbor((0, 0), "left"))
        self.assertIsNone(neighbor((GRID_WIDTH - 1, GRID_HEIGHT - 1), "down"))

    def test_path_is_shortest_and_reaches_goal(self):
        path = find_path((5, 5), (9, 7))
        self.assertEqual(len(path), 4)
        tile = (5, 5)
        for direction in path:
            tile = neighbor(tile, direction)
        self.assertEqual(tile, (9, 7))

    def walk(self, tile, path):
        for direction in path:
            tile = neighbor(tile, direction)
            self.assertIsNotNone(tile)
        return tile

    def test_nobody_walks_into_the_tree(self):
        x, y = TREE_TILE
        self.assertIsNone(neighbor((x - 1, y), "right"))

    def test_path_goes_around_the_tree(self):
        x, y = TREE_TILE
        self.assertEqual(self.walk((x - 3, y), find_path((x - 3, y), (x + 3, y))), (x + 3, y))

    def test_path_to_the_tree_stops_beside_it(self):
        x, y = TREE_TILE
        self.assertEqual(self.walk((x - 5, y), find_path((x - 5, y), TREE_TILE)), (x - 1, y))

    def test_new_players_do_not_stand_on_each_other(self):
        world = World()
        places = SPAWN_ROWS ** 2
        players = [world.add_player(Profile(f"Jonas {i}")) for i in range(places + 1)]
        self.assertEqual(players[0].position, SPAWN_TILE)
        self.assertEqual(len({player.position for player in players[:places]}), places)
        self.assertEqual(players[-1].position, SPAWN_TILE)  # no free places left

    def test_nobody_walks_into_the_house(self):
        self.assertLessEqual(tiles_of(HOUSE), BLOCKED_TILES)
        x, y, _, _ = HOUSE
        self.assertIsNone(neighbor((x - 1, y), "right"))

    def test_every_free_tile_can_be_reached(self):
        reached, waiting = {SPAWN_TILE}, [SPAWN_TILE]
        while waiting:
            tile = waiting.pop()
            for direction in DIRECTIONS:
                target = neighbor(tile, direction)
                if target and target not in reached:
                    reached.add(target)
                    waiting.append(target)
        self.assertEqual(len(reached), GRID_WIDTH * GRID_HEIGHT - len(BLOCKED_TILES))

    def test_village_leaves_room_for_players_and_the_cyclops(self):
        size = SPAWN_SPACING * (SPAWN_ROWS - 1) + 1
        self.assertFalse(tiles_of((*SPAWN_TILE, size, size)) & BLOCKED_TILES)
        (x, y), stroll = CYCLOPS_HOME, ceil(STROLL_DISTANCE)
        size = 2 * stroll + 1
        area = (x - stroll, y - stroll, size, size)
        self.assertFalse(tiles_of(area) & BLOCKED_TILES)

    def test_path_to_own_tile_is_empty(self):
        self.assertEqual(find_path((5, 5), (5, 5)), [])


if __name__ == "__main__":
    unittest.main()

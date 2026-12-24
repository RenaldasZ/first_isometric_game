import unittest

from client.core.pathfinding import find_path
from shared.world import DIRECTION_VECTORS, DIRECTIONS, GRID_HEIGHT, GRID_WIDTH, TREE_TILE, neighbor


class WorldTest(unittest.TestCase):
    def test_every_direction_has_a_vector(self):
        self.assertEqual(set(DIRECTIONS), set(DIRECTION_VECTORS))

    def test_neighbor_stays_on_the_map(self):
        self.assertEqual(neighbor((5, 5), "up_right"), (6, 4))
        self.assertIsNone(neighbor((0, 0), "left"))
        self.assertIsNone(neighbor((GRID_WIDTH - 1, GRID_HEIGHT - 1), "down"))

    def test_path_is_shortest_and_reaches_goal(self):
        path = find_path((5, 5), (9, 2))
        self.assertEqual(len(path), 4)
        tile = (5, 5)
        for direction in path:
            tile = neighbor(tile, direction)
        self.assertEqual(tile, (9, 2))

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

    def test_path_to_own_tile_is_empty(self):
        self.assertEqual(find_path((5, 5), (5, 5)), [])


if __name__ == "__main__":
    unittest.main()

import unittest

from client.core.grid import cart_to_iso, iso_to_cart
from client.core.pathfinding import find_path
from shared.world import DIRECTION_VECTORS, DIRECTIONS, GRID_HEIGHT, GRID_WIDTH, neighbor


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

    def test_path_to_own_tile_is_empty(self):
        self.assertEqual(find_path((5, 5), (5, 5)), [])

    def test_screen_point_maps_back_to_its_tile(self):
        x, y = cart_to_iso(7, 3)
        self.assertEqual(iso_to_cart(x, y + 48), (7, 3))

    def test_point_just_outside_the_map_is_not_tile_zero(self):
        self.assertEqual(iso_to_cart(0, -48), (-1, -1))


if __name__ == "__main__":
    unittest.main()

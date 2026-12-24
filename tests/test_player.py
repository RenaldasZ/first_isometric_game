import unittest

from client.config import PLAYER_SPEED
from client.core.player import Player

TILE_TIME = 1 / PLAYER_SPEED


class PlayerTest(unittest.TestCase):
    def test_walks_through_tiles_without_losing_time(self):
        player = Player((5, 5))
        player.move_to((6, 5), "right")
        player.move_to((6, 6), "down")
        player.update(TILE_TIME * 1.5)
        self.assertEqual(player.position, (6, 5.5))
        self.assertEqual(player.direction, "down")

    def test_next_step_can_be_chosen_before_arriving(self):
        player = Player((5, 5))
        player.move_to((6, 5), "right")
        self.assertFalse(player.is_ready_for_step)
        player.update(TILE_TIME * 0.6)
        self.assertTrue(player.is_ready_for_step)

    def test_correction_replaces_planned_steps(self):
        player = Player((5, 5))
        player.move_to((6, 5), "right")
        player.move_to((7, 5), "right")
        player.correct((5, 5), "left")
        player.update(TILE_TIME)
        self.assertEqual(player.position, (5, 5))
        self.assertFalse(player.is_moving)


if __name__ == "__main__":
    unittest.main()

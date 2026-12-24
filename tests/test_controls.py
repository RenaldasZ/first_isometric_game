import unittest

from client.core.input import MoveControls
from client.core.player import Player

NO_KEYS = (0, 0)


class MoveControlsTest(unittest.TestCase):
    def setUp(self):
        self.controls = MoveControls()
        self.player = Player((5, 5))

    def test_click_walks_the_whole_path(self):
        self.controls.press((7, 5), self.player)
        self.controls.release()
        steps = [self.controls.next_step(self.player, NO_KEYS, None) for _ in range(3)]
        self.assertEqual(steps, ["right", "right", None])

    def test_keyboard_cancels_the_path(self):
        self.controls.press((9, 5), self.player)
        self.assertEqual(self.controls.next_step(self.player, (0, -1), (9, 5)), "up")
        self.assertIsNone(self.controls.next_step(self.player, NO_KEYS, (9, 5)))

    def test_holding_the_mouse_follows_it(self):
        self.controls.press((9, 5), self.player)
        self.assertEqual(self.controls.next_step(self.player, NO_KEYS, (5, 9)), "down")

    def test_no_new_step_while_moving(self):
        self.player.move_to((6, 5), "right")
        self.assertIsNone(self.controls.next_step(self.player, (1, 0), None))


if __name__ == "__main__":
    unittest.main()

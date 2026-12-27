import unittest
from unittest.mock import patch

from client.core.input import MoveControls
from client.core.unit import Unit

NO_KEYS = (0, 0)


class MoveControlsTest(unittest.TestCase):
    def setUp(self):
        self.controls = MoveControls()
        self.player = Unit((5, 5))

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
        self.player.move_to((6, 5))
        self.assertIsNone(self.controls.next_step(self.player, (1, 0), None))

    def test_releasing_two_keys_one_after_another_makes_no_extra_step(self):
        with patch("client.core.input.monotonic") as clock:
            clock.return_value = 10.0
            self.assertEqual(self.controls.next_step(self.player, (1, 1), None), "down_right")
            clock.return_value = 10.05
            self.assertIsNone(self.controls.next_step(self.player, (1, 0), None))
            self.assertEqual(self.controls.next_step(self.player, (-1, 0), None), "left")
            clock.return_value = 10.2  # still held, so it is a real turn
            self.assertEqual(self.controls.next_step(self.player, (1, 0), None), "right")

    def test_clicked_enemy_is_approached_only_until_in_reach(self):
        self.controls.press_enemy(Unit((9, 5), kind="cyclops"))
        steps = 0
        while direction := self.controls.next_step(self.player, NO_KEYS, None):
            self.assertEqual(direction, "right")
            self.player.tile = self.player.position = (self.player.tile[0] + 1, 5)
            steps += 1
        self.assertEqual(steps, 2)

    def test_dead_target_is_forgotten(self):
        enemy = Unit((9, 5), kind="cyclops")
        self.controls.press_enemy(enemy)
        enemy.hp = 0
        self.assertIsNone(self.controls.next_step(self.player, NO_KEYS, None))
        self.assertIsNone(self.controls.target)


if __name__ == "__main__":
    unittest.main()

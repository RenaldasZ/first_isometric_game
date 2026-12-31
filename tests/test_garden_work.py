"""Picking vegetables: the player may come to a bed from any side."""
import unittest
from types import SimpleNamespace

from client.scenes.garden_work import GardenWork
from shared.quests import Quest, picking_place
from shared.world import VEGETABLES


class GardenWorkTest(unittest.TestCase):
    def test_vegetable_is_in_reach_from_every_side(self) -> None:
        work, quest = object.__new__(GardenWork), Quest(stage="picking")
        for i, ((x, y), _) in enumerate(VEGETABLES):
            only_this = Quest(stage="picking", picked=tuple(other != i for other in range(len(VEGETABLES))))
            for tile in ((x, y - 1), picking_place(i)):
                self.assertEqual(work.vegetable_in_reach(SimpleNamespace(tile=tile), only_this), i)
        self.assertIsNone(work.vegetable_in_reach(SimpleNamespace(tile=(10, 10)), quest))


if __name__ == "__main__":
    unittest.main()

import random
from math import pi, sin

from ursina import Vec3, camera

from client.core.unit import Unit
from client.world.character import PICK_HOLDS, PICK_THROWS, Character
from client.world.shapes import to_3d
from client.world.vegetables import RIPE_ROW, make_basket, make_vegetable
from shared.quests import Quest, picking_place
from shared.units import distance
from shared.world import BASKET_TILE, VEGETABLES, Tile

NEAR = 1.6  # tiles: from here the player steps to the vegetable without being told exactly where
GROUND = 0.09  # height of the soil at the edge of a bed
HAND_HEIGHT = 0.20  # how high above the soil the leaves are held
FLIGHT_TIME, FLIGHT_HEIGHT = 0.5, 0.7


def how_far(player: Unit, vegetable: int) -> float:
    """To the vegetable, or to the place from which it is picked: the player may come from any side of the bed."""
    return min(distance(player.tile, picking_place(vegetable)), distance(player.tile, VEGETABLES[vegetable][0]))


class GardenWork:
    """The ripe vegetables, the basket for them and the vegetable that the player goes to pick."""

    def __init__(self) -> None:
        rng = random.Random(8)  # the same for every player
        self.vegetables = [make_vegetable(kind, rng) for _, kind in VEGETABLES]
        self.basket = make_basket()
        self.basket.position = to_3d(*BASKET_TILE)
        self.basket.rotation_y = camera.rotation_y + 20
        self.was_picked = [False] * len(VEGETABLES)
        self.in_hands: int | None = None  # the vegetable that is on its way to the basket
        self.thrown_from = Vec3(0, 0, 0)
        self.chosen: int | None = None  # the player clicked it: walk there and pick it
        for vegetable in range(len(VEGETABLES)):
            self._plant(vegetable)

    def refresh(self, quest: Quest, picker: Character | None) -> None:
        """picker is the figure of the local player."""
        if self.chosen is not None and not quest.can_pick(self.chosen):
            self.chosen = None
        for vegetable, is_picked in enumerate(quest.picked):
            if is_picked == self.was_picked[vegetable]:
                continue
            self.was_picked[vegetable] = is_picked
            if not is_picked:  # another character has entered the game
                self._plant(vegetable)
            elif picker and picker.pick_time < PICK_THROWS:
                self._finish_throw()
                self.in_hands = vegetable
                self.thrown_from = self.vegetables[vegetable].position
            else:  # picked some time ago
                self._put_in_basket(vegetable)
        if self.in_hands is not None:
            self._move_to_basket(self.in_hands, picker)

    def _move_to_basket(self, vegetable: int, picker: Character | None) -> None:
        """The vegetable waits for the hands, goes up with them and flies into the basket."""
        flown = (picker.pick_time - PICK_THROWS) / FLIGHT_TIME if picker else 1
        if flown >= 1:
            self._finish_throw()
            return
        thing = self.vegetables[vegetable]
        if flown <= 0:
            if picker.pick_time >= PICK_HOLDS:
                thing.position = picker.between_hands - Vec3(0, HAND_HEIGHT, 0)
                self.thrown_from = thing.position
            return
        goal = self._place_in_basket(vegetable)
        thing.position = self.thrown_from + (goal - self.thrown_from) * flown
        thing.y += FLIGHT_HEIGHT * sin(pi * flown)
        thing.rotation = self._turn_in_basket(vegetable) * flown

    def _finish_throw(self) -> None:
        if self.in_hands is not None:
            self._put_in_basket(self.in_hands)
            self.in_hands = None

    def _plant(self, vegetable: int) -> None:
        (x, y), _ = VEGETABLES[vegetable]
        self.vegetables[vegetable].position = Vec3(x + 0.5, GROUND, -(y + RIPE_ROW))
        self.vegetables[vegetable].rotation = (0, 0, 0)

    def _put_in_basket(self, vegetable: int) -> None:
        self.vegetables[vegetable].position = self._place_in_basket(vegetable)
        self.vegetables[vegetable].rotation = self._turn_in_basket(vegetable)

    @staticmethod
    def _place_in_basket(vegetable: int) -> Vec3:
        """Side by side in two rows, seen from the camera."""
        row, column = divmod(vegetable, 3)
        toward_camera = Vec3(camera.back.x, 0, camera.back.z).normalized()
        return (
            to_3d(*BASKET_TILE, height=0.20 + 0.03 * (vegetable % 2))
            + camera.right * (column - 1) * 0.13 + toward_camera * (0.5 - row) * -0.17
        )

    @staticmethod
    def _turn_in_basket(vegetable: int) -> Vec3:
        return Vec3(12 * (vegetable % 2 * 2 - 1), 70 * vegetable, 10 * (vegetable % 3 - 1))

    # --- What the player can pick ---

    @staticmethod
    def nearest(player: Unit, quest: Quest) -> int | None:
        left = [i for i in range(len(VEGETABLES)) if quest.can_pick(i)]
        return min(left, key=lambda i: how_far(player, i), default=None)

    @staticmethod
    def vegetable_at(tile: Tile | None, quest: Quest) -> int | None:
        """The vegetable on this tile, if it can be picked now."""
        return next((i for i, (at, _) in enumerate(VEGETABLES) if at == tile and quest.can_pick(i)), None)

    def vegetable_in_reach(self, player: Unit, quest: Quest) -> int | None:
        nearest = self.nearest(player, quest)
        if nearest is None or how_far(player, nearest) > NEAR:
            return None
        return nearest

    def is_ready_to_pick(self, player: Unit) -> bool:
        """The player has come to the chosen vegetable."""
        return self.chosen is not None and player.tile == picking_place(self.chosen)

    @staticmethod
    def top_of(vegetable: int) -> Vec3:
        """The place above it, for the arrow that shows the way."""
        (x, y), _ = VEGETABLES[vegetable]
        return Vec3(x + 0.5, 0.9, -(y + RIPE_ROW))

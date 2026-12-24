from collections import deque
from math import hypot

from client.config import PLAYER_SPEED
from shared.world import Direction, Tile

NEXT_STEP_DISTANCE = 0.5  # tiles left to walk when the next step may already be chosen
CATCH_UP_DISTANCE = 2.2  # tiles behind at which a player starts to walk faster
CATCH_UP_SPEED = 1.3


class Player:
    """A player as seen by this client: `tile` is where they are, `position` is where they are drawn.

    The drawn position visits every tile in turn. New steps are added before the last one is
    finished, so walking never pauses between tiles, even for players seen over the network.
    """

    def __init__(self, tile: Tile, direction: Direction = "down") -> None:
        self.tile = tile
        self.position: tuple[float, float] = tile
        self.direction = direction  # where the drawn character faces
        self._steps: deque[tuple[Tile, Direction]] = deque()

    @property
    def is_moving(self) -> bool:
        return bool(self._steps)

    @property
    def is_ready_for_step(self) -> bool:
        return self._distance_left() <= NEXT_STEP_DISTANCE

    def move_to(self, tile: Tile, direction: Direction) -> None:
        self.tile = tile
        self._steps.append((tile, direction))
        self.direction = self._steps[0][1]

    def correct(self, tile: Tile, direction: Direction) -> None:
        """Forget the planned steps and walk straight to where the server says we are."""
        self._steps.clear()
        self.move_to(tile, direction)

    def update(self, delta_time: float) -> None:
        """Walk along the planned steps at a constant speed."""
        distance = PLAYER_SPEED * delta_time
        if self._distance_left() > CATCH_UP_DISTANCE:
            distance *= CATCH_UP_SPEED

        while self._steps and distance > 0:
            tile, self.direction = self._steps[0]
            x, y = self.position
            dx, dy = tile[0] - x, tile[1] - y
            to_tile = hypot(dx, dy)
            if to_tile > distance:
                self.position = (x + dx / to_tile * distance, y + dy / to_tile * distance)
                return
            self.position = tile
            distance -= to_tile
            self._steps.popleft()

    def _distance_left(self) -> float:
        total = 0.0
        x, y = self.position
        for tile, _ in self._steps:
            total += hypot(tile[0] - x, tile[1] - y)
            x, y = tile
        return total

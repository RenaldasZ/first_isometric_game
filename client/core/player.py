from math import hypot

from client.config import PLAYER_SPEED
from shared.world import Direction, Tile


class Player:
    """A player as seen by this client: `tile` is where they are, `position` is where they are drawn."""

    def __init__(self, tile: Tile, direction: Direction = "down") -> None:
        self.tile = tile
        self.direction = direction
        self.position: tuple[float, float] = tile

    @property
    def is_moving(self) -> bool:
        return self.position != self.tile

    def move_to(self, tile: Tile, direction: Direction) -> None:
        self.tile = tile
        self.direction = direction

    def update(self, delta_time: float) -> None:
        """Slide the drawn position toward the tile at a constant speed."""
        x, y = self.position
        dx, dy = self.tile[0] - x, self.tile[1] - y
        distance = hypot(dx, dy)
        step = PLAYER_SPEED * delta_time
        if distance <= step:
            self.position = self.tile
        else:
            self.position = (x + dx / distance * step, y + dy / distance * step)

"""A sheep as seen by this client. It walks like others, but nobody can walk through it."""
from dataclasses import replace

from client.core.unit import Unit
from shared.flock import body_of
from shared.units import GAITS, Gait
from shared.world import Direction, Tile


class SheepUnit(Unit):
    def __init__(self, tile: Tile, direction: Direction = "down", *args, **more) -> None:
        super().__init__(tile, direction, *args, **more)
        self.direction = direction  # `looks_toward` is for the picture, this is where the server's sheep looks

    @property
    def body(self) -> frozenset[Tile]:
        """The tiles that it takes, the same as on the server."""
        return body_of(self.tile, self.direction)

    def walk_to(self, tile: Tile, direction: Direction, gait: Gait = "walk") -> None:
        self.direction = direction
        self.stats = replace(self.stats, speed=GAITS["sheep"][gait])
        self.move_to(tile)

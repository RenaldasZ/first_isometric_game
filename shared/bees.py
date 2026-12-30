"""How the bees from the hollow tree chase whoever takes their wax. The server decides whom they sting;
the client moves its own swarm in the same way, so both know where it is.
"""
from dataclasses import dataclass
from math import hypot

from shared.forest import BEE_TREE, distance_to_stream
from shared.world import Tile

GATHERING_TIME = 0.7  # seconds after the wax is taken; they come out of the hollow, and only then fly
SPEED = 5.6  # tiles per second; faster than any player
STING_REACH = 0.8  # tiles
STING_PAUSE = 1.0  # seconds
STING_DAMAGE = (5, 9)
WATER_SAVES = 2.4  # tiles from the middle of the stream: right on its bank
TIRED_AFTER = 40.0  # seconds; nobody is chased forever


@dataclass
class Swarm:
    leaves_in: float  # seconds until they fly after the thief
    position: tuple[float, float] = BEE_TREE
    age: float = 0.0  # seconds since the hand touched the wax

    @property
    def is_flying(self) -> bool:
        return self.age >= self.leaves_in

    def chase(self, goal: tuple[float, float], seconds: float) -> None:
        """Fly straight to that place: trees do not stop bees."""
        self.age += seconds
        if not self.is_flying:
            return
        (x, y), way = self.position, SPEED * seconds
        dx, dy = goal[0] - x, goal[1] - y
        left = hypot(dx, dy)
        self.position = goal if left <= way else (x + dx / left * way, y + dy / left * way)


def is_saved_by_water(tile: Tile) -> bool:
    return distance_to_stream(tile[0] + 0.5, tile[1] + 0.5) <= WATER_SAVES

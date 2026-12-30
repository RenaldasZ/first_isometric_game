"""The sheep of Polyphemus. They graze in the meadow by his cave, and now and then one of them walks a little.

They keep away from each other, from trees and from players, so there is always a way around them.
Nobody can hurt them.
"""
import random
from math import inf

from server.world import Unit, World
from shared.flock import body_of
from shared.forest import CAVE_DOOR, MEADOW
from shared.units import STATS, distance
from shared.world import DIRECTION_VECTORS, DIRECTIONS, Direction, Tile

HOMES: tuple[tuple[Tile, Direction], ...] = (  # where they stand when the server starts, and where they look
    ((45, 12), "down_left"), ((50, 12), "right"), ((46, 16), "up_right"),
    ((49, 15), "down"), ((52, 15), "down_right"), ((49, 18), "left"),
)
ROAMS = 5.0  # tiles from the middle of the meadow
APART = 1.5  # tiles from its body to everything else: one tile is always free between them
FROM_DOOR = 3.0  # tiles; the way into the cave stays open
STANDS_FOR = (6.0, 20.0)  # seconds, shortest and longest
STEPS = (2, 5)  # of one walk
STEP_HEAD_START = 0.12  # the next step is announced a little earlier, so clients never see a pause
AROUND = tuple(DIRECTION_VECTORS[name] for name in DIRECTIONS)  # the neighbours of a tile
# All directions in a circle: each one is an eighth of a turn from the next.
CIRCLE: tuple[Direction, ...] = ("up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left")


class Sheep:
    def __init__(self, world: World, unit: Unit) -> None:
        self.world = world
        self.unit = unit
        self.steps_left = 0
        self.next_at: float | None = None  # when it takes the next step

    def think(self, now: float) -> None:
        if self.next_at is None:
            self.next_at = now + random.uniform(0, STANDS_FOR[1])  # they do not all start together
        if now < self.next_at:
            return
        is_walking = self.steps_left > 0
        if not is_walking:
            self.steps_left = random.randint(*STEPS)
        direction = self._choose_way(is_walking)
        if not direction:
            self._stand(now)
            return
        self.world.move(self.unit, direction)
        self.steps_left -= 1
        length = distance((0, 0), DIRECTION_VECTORS[direction])
        self.next_at = now + length / STATS["sheep"].speed - STEP_HEAD_START
        if not self.steps_left:
            self._stand(self.next_at)

    def _stand(self, now: float) -> None:
        self.steps_left = 0
        self.next_at = now + random.uniform(*STANDS_FOR)

    def _choose_way(self, is_walking: bool) -> Direction | None:
        """Mostly straight on. It turns around only if there is no other way, and never while it walks."""
        looks = CIRCLE.index(self.unit.direction)
        for turns in ((0, 0, 1, -1), (2, -2), (3, -3), (4,))[:1 if is_walking else None]:
            ways = [CIRCLE[(looks + turn) % len(CIRCLE)] for turn in turns]
            free = [way for way in ways if self._has_room(way)]
            if free:
                return random.choice(free)
        return None

    def _has_room(self, direction: Direction) -> bool:
        """After one step this way."""
        x, y = self.unit.position
        dx, dy = DIRECTION_VECTORS[direction]
        tile = (x + dx, y + dy)
        if distance(tile, MEADOW) > ROAMS:
            return False
        others = [part for unit in self.world.units.values() if unit is not self.unit for part in unit.body]
        return all(
            distance(part, CAVE_DOOR) >= FROM_DOOR
            and all(self.world.place.is_free((part[0] + dx, part[1] + dy)) for dx, dy in AROUND)
            and all(distance(part, other) >= APART for other in others)
            for part in body_of(tile, direction)
        )


class Flock:
    def __init__(self, world: World) -> None:
        self.world = world
        self.sheep = [Sheep(world, self._add(home, direction)) for home, direction in HOMES]

    def _add(self, home: Tile, direction: Direction) -> Unit:
        unit = self.world.add(Unit("sheep", home=home, respawn_time=inf))
        unit.direction = direction  # nobody is in the game yet, so nobody has to be told
        return unit

    def think(self, now: float) -> None:
        for sheep in self.sheep:
            sheep.think(now)

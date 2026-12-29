"""Polyphemus comes home. It begins a little after somebody has entered the empty cave.

It gets dark, he throws firewood in, his sheep walk to their places, he comes after them and rolls the stone over
the opening. There is no fight yet, so after some time he rolls it away again. When everybody has left, the cave
is empty, and the next player will see it all from the beginning.
"""
from math import inf

from server.messages import CaveEvent
from server.world import Unit, World
from shared.cave import CAVE_BLOCKED
from shared.homecoming import (
    FALLS_IN, HIS_TILE, LANE, MIDDLE, ROLL_TIME, SETS_OFF, STONE_TILE, Stage, closed_tiles, is_way_out_free, room_of_giant,
)
from shared.pathfinding import find_path
from shared.units import GAITS, STATS, distance
from shared.world import DIRECTION_VECTORS, Direction, Tile

LOOKS_AROUND_FOR = 5.0  # seconds: the player sees the cave in the light of the day
DUSK_LASTS = 11.0
AFTER_WOOD = 2.2  # seconds from the crash until the first sheep
SHEEP_APART = 2.8  # seconds between two of them
HE_FOLLOWS_AFTER = 5.0  # seconds after the last one
LONGEST_FLOCK = 25.0  # seconds after the last one; then he does not wait for those who still stand in his way
BREATHES_FOR = 0.8  # seconds before and after he rolls the stone
NIGHT_LASTS = 60.0
STEP_HEAD_START = 0.12  # the next step is announced a little earlier, so clients never see a pause
WAITS_FOR = 0.5  # seconds, when somebody stands in the way
OUTSIDE_X = 3  # of the first tile of the sheep: they come out of the dark behind the opening
LANE_STARTS = min(x for x, _ in LANE)
TUNNEL = frozenset((x, MIDDLE + aside) for x in range(-2, LANE_STARTS + 1) for aside in (-1, 0, 1))
HE_STARTS_AT: Tile = (-2, MIDDLE)
PLACES: tuple[Tile, ...] = ((27, 21), (23, 18), (23, 25), (19, 16), (19, 24), (13, 23))  # of the sheep; the farthest goes first


def _has_room(tile: Tile) -> bool:
    x, y = tile
    return tile not in CAVE_BLOCKED and all((x + dx, y + dy) not in CAVE_BLOCKED for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


NARROW = frozenset(  # where a sheep does not go
    (x, y) for x in range(-3, 40) for y in range(40) if (x, y) not in TUNNEL and not _has_room((x, y))
) | closed_tiles("home")


def _toward(start: Tile, end: Tile) -> Direction:
    """The first step of the straight way."""
    step = tuple((b > a) - (b < a) for a, b in zip(start, end))
    return next(direction for direction, vector in DIRECTION_VECTORS.items() if vector == step)


class Walker:
    """A sheep or the giant on the way to a place. It waits while somebody stands there."""

    def __init__(self, world: World, unit: Unit, goal: Tile, speed: float) -> None:
        self.world, self.unit, self.goal, self.speed = world, unit, goal, speed
        self.next_at = 0.0

    @property
    def has_come(self) -> bool:
        return self.unit.position == self.goal

    def think(self, now: float) -> None:
        if self.has_come or now < self.next_at:
            return
        direction = self._choose_way()
        if not direction:
            self.next_at = now + WAITS_FOR
            return
        self.world.wade(self.unit, direction, "trot")
        self.next_at = now + distance((0, 0), DIRECTION_VECTORS[direction]) / self.speed - STEP_HEAD_START

    def _choose_way(self) -> Direction | None:
        x, y = self.unit.position
        if self.unit.kind == "polyphemus":  # he keeps to the middle, where nobody can be in his way
            return _toward((x, y), self.goal if abs(self.goal[0] - x) == 1 else (self.goal[0], MIDDLE))
        if x < LANE_STARTS:
            return "right"
        others = {tile for unit in self.world.units.values() if unit is not self.unit for tile in unit.body}
        path = find_path(self.unit.position, self.goal, NARROW | others)
        if not path:
            return None
        dx, dy = DIRECTION_VECTORS[path[0]]
        head = (x + 2 * dx, y + 2 * dy)
        return None if head in others else path[0]


class Homecoming:
    def __init__(self, world: World) -> None:
        self.world = world
        self.stage: Stage = "day"
        self.began_at = 0.0
        self.sheep: list[Walker] = []
        self.giant: Walker | None = None
        self._is_empty = True

    def event(self, now: float) -> CaveEvent:
        return CaveEvent(stage=self.stage, seconds=0 if self._is_empty else max(now - self.began_at, 0))

    def think(self, now: float) -> None:
        if not any(unit.kind == "player" for unit in self.world.units.values()):
            self._empty()
            return
        if self._is_empty:
            self._is_empty = False
            self.began_at = now
        for walker in (*self.sheep, *((self.giant,) if self.giant else ())):
            walker.think(now)
        passed = now - self.began_at
        match self.stage:
            case "day" if passed >= LOOKS_AROUND_FOR:
                self._go_on("dusk", now)
            case "dusk" if passed >= DUSK_LASTS:
                self._go_on("wood", now)
            case "wood" if passed >= FALLS_IN + AFTER_WOOD:
                self._go_on("flock", now)
            case "flock":
                self._bring_flock(passed, now)
            case "shut" if passed >= ROLL_TIME + BREATHES_FOR:
                self._walk_home(now)
            case "home" if passed >= NIGHT_LASTS:
                self.giant.goal = STONE_TILE
                self._go_on("dawn", now)
            case "dawn" if passed >= SETS_OFF + ROLL_TIME + BREATHES_FOR:
                self._walk_home(now)

    def _go_on(self, stage: Stage, now: float) -> None:
        self.stage, self.began_at = stage, now
        self.world.close(closed_tiles(stage), is_door_shut=not is_way_out_free(stage))
        self.world.events.append(self.event(now))

    def _bring_flock(self, passed: float, now: float) -> None:
        if len(self.sheep) < len(PLACES):
            if passed >= SHEEP_APART * len(self.sheep):
                # They do not walk in one line. On the other side stands the stone.
                y = MIDDLE - len(self.sheep) % 2
                self.sheep.append(self._bring("sheep", (OUTSIDE_X, y), PLACES[len(self.sheep)], GAITS["sheep"]["trot"]))
            return
        since_last = passed - SHEEP_APART * (len(PLACES) - 1)
        if not self.giant:
            is_free = not any(walker.unit.body & LANE for walker in self.sheep)
            if since_last >= HE_FOLLOWS_AFTER and is_free or since_last >= LONGEST_FLOCK:
                self.giant = self._bring("polyphemus", HE_STARTS_AT, STONE_TILE, STATS["polyphemus"].speed)
        elif self._has_stood(now):
            self._go_on("shut", now)

    def _bring(self, kind, tile: Tile, goal: Tile, speed: float) -> Walker:
        unit = self.world.add(Unit(kind, home=tile, respawn_time=inf, looks="right"))
        return Walker(self.world, unit, goal, speed)

    def _has_stood(self, now: float) -> bool:
        """He has come, and has stood there for a moment."""
        return self.giant.has_come and now >= self.giant.next_at + STEP_HEAD_START + BREATHES_FOR

    def _walk_home(self, now: float) -> None:
        self.giant.goal = HIS_TILE
        if self._has_stood(now):
            self._go_on("home" if self.stage == "shut" else "open", now)

    def _empty(self) -> None:
        """Everybody has left."""
        self._is_empty = True
        if self.stage == "day":
            return
        for walker in (*self.sheep, *((self.giant,) if self.giant else ())):
            self.world.remove(walker.unit.id)
        self.sheep, self.giant, self.stage = [], None, "day"
        self.world.close(frozenset(), is_door_shut=False)

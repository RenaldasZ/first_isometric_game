"""The leap over a bull: how it runs, and when a player may leap. The server and the clients count the same way.

The bull runs along a straight line. The player stands on that line, and at the right moment runs to meet it.
"""
from dataclasses import dataclass
from math import hypot, sqrt

from shared.bull_yard import SAND
from shared.units import CHARGING, Kind, distance
from shared.world import Tile, tiles_of

Place = tuple[float, float]

GAINS_SPEED = 0.45  # seconds until it runs at its full speed
SLOWS = 2.4  # tiles at the end of the way
LONGEST_AWAY = 0.9  # tiles from the line to a player who can still leap
MEETS_AT, LANDS_AT = 1.5, 3.0  # tiles forward from the player: where the bull is under them, and where they land
# Seconds from pressing the key until the bull is under the player. Outside of these it is too late or too early.
SOONEST, LATEST = 0.40, 0.95
FALLS_FOR = 0.625  # seconds from that moment until the feet are on the sand again
STANDS_UP = 0.45  # and until the player can run


def _bull_ground() -> frozenset[Tile]:
    """Where its middle may be. Its head is farther, so it does not come near the edge, and Ariadne stands at the far one."""
    left, far, width, depth = SAND
    return frozenset(tiles_of((left + 1, far + 2, width - 2, depth - 3)))


BULL_GROUND = _bull_ground()


def body_of_bull(tile: Tile) -> frozenset[Tile]:
    """The tiles that it takes while it stands or walks. It is long, and turns slowly, so they are all around it."""
    x, y = tile
    return frozenset((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))


@dataclass(frozen=True)
class Run:
    """One straight run of the bull, or of the Minotaur: he does not slow down before the wall."""

    start: Place
    end: Place
    kind: Kind = "bull"

    @property
    def length(self) -> float:
        return distance(self.start, self.end)

    @property
    def way(self) -> Place:
        """One tile long."""
        return (self.end[0] - self.start[0]) / self.length, (self.end[1] - self.start[1]) / self.length

    @property
    def _slows(self) -> float:
        return min(SLOWS, self.length / 2) if self.kind == "bull" else 0.0

    @property
    def lasts(self) -> float:
        """Seconds."""
        speed = CHARGING[self.kind].speed
        return (self.length - self._slows) / speed + GAINS_SPEED / 2 + 2 * self._slows / speed

    def done(self, seconds: float) -> float:
        """Tiles so many seconds after it started."""
        speed = CHARGING[self.kind].speed
        if seconds <= 0:
            return 0.0
        if seconds < GAINS_SPEED:
            return min(speed * seconds ** 2 / (2 * GAINS_SPEED), self.length)
        tiles, free = speed * (seconds - GAINS_SPEED / 2), self.length - self._slows
        if tiles <= free or not self._slows:
            return min(tiles, self.length)
        late = min((tiles - free) / speed, 2 * self._slows / speed)
        return free + speed * late - (speed * late) ** 2 / (4 * self._slows)

    def reaches(self, tiles: float) -> float:
        """Seconds from the start until it has run so far."""
        speed = CHARGING[self.kind].speed
        gaining, free = speed * GAINS_SPEED / 2, self.length - self._slows
        if tiles <= gaining:
            return sqrt(2 * GAINS_SPEED * max(tiles, 0) / speed)
        if tiles <= free or not self._slows:
            return tiles / speed + GAINS_SPEED / 2
        part = min((tiles - free) / self._slows, 1)
        return free / speed + GAINS_SPEED / 2 + 2 * self._slows / speed * (1 - sqrt(1 - part))

    def place(self, tiles: float) -> Place:
        return self.start[0] + self.way[0] * tiles, self.start[1] + self.way[1] * tiles

    def along(self, place: Place) -> float:
        """How many tiles from the start the nearest place of the line is."""
        return (place[0] - self.start[0]) * self.way[0] + (place[1] - self.start[1]) * self.way[1]

    def is_at(self, place: Place, away: float = LONGEST_AWAY) -> bool:
        """Does somebody who stands here stand in its way?"""
        along = self.along(place)
        x, y = self.place(along)
        return 0 < along < self.length + 0.5 and hypot(place[0] - x, place[1] - y) <= away

    def meets_in(self, place: Place, seconds: float) -> float:
        """Seconds until the bull is under a player who leaps from here now. seconds: since it started to run."""
        return self.reaches(self.along(place) - MEETS_AT) - seconds

    def meeting_place(self, place: Place) -> Place:
        """Where the bull is when it is under them."""
        return self.place(self.along(place) - MEETS_AT)

    def lands_at(self, place: Place) -> Tile:
        """Behind the bull, on its line."""
        x, y = self.place(self.along(place) - LANDS_AT)
        return round(x), round(y)


def is_time_to_leap(meets_in: float) -> bool:
    return SOONEST <= meets_in <= LATEST

"""What boars and wolves have in common: walking from tile to tile, and an attack along a straight line.

The line goes through the place where the player was a moment before. Whoever steps aside is safe.
"""
import random
from dataclasses import dataclass
from math import hypot

from server.world import Unit, World
from shared.pathfinding import find_path
from shared.units import CHARGING, GAITS, Gait, distance
from shared.world import BLOCKED_TILES, DIRECTION_VECTORS, Direction, Tile, in_bounds

STROLL_DISTANCE = 2.5  # tiles from home
STEP_HEAD_START = 0.12  # the next step is announced a little earlier, so clients never see a pause

Place = tuple[float, float]


@dataclass
class Charge:
    start: Tile
    end: Tile
    starts_at: float
    done: float = 0.0  # tiles

    @property
    def length(self) -> float:
        return distance(self.start, self.end)

    def place(self, done: float) -> Place:
        part = done / self.length
        return tuple(a + (b - a) * part for a, b in zip(self.start, self.end))


class Charger:
    """Controls one unit. A child class decides when to attack."""

    stops_before = 1.0  # tiles between the middle of its body and the one it has hit
    after_hit = 1.2  # seconds it stands after it has hit somebody
    turn_time = 0.45  # seconds between two charges, for the one that makes several in a row
    charge_pause = (0.3, 0.9)  # seconds between coming to its senses and the next attack

    def __init__(self, world: World, unit: Unit) -> None:
        self.world = world
        self.unit = unit
        self.charging = CHARGING[unit.kind]
        self.charge: Charge | None = None
        self.charges_made = 0  # since it was dizzy
        self.busy_until = 0.0
        self.arrives_at = 0.0  # when the current step ends

    def is_busy(self, now: float) -> bool:
        return now < self.busy_until or now < self.arrives_at - STEP_HEAD_START

    def notice_push(self, now: float) -> bool:
        """Has the wave thrown it back just now? Then it forgets what it was doing."""
        if self.unit.knocked_until <= max(now, self.busy_until):
            return False
        self.charge = None
        self.charges_made = 0
        self.busy_until = self.unit.knocked_until
        return True

    # --- The attack ---

    def end_of_charge(self, target: Tile) -> Tile | None:
        return charge_end(
            self.unit.position, target, self.world.place.blocked, self.charging.runs_past, self.charging.shortest
        )

    def start_charge(self, end: Tile, now: float) -> None:
        self.charge = Charge(self.unit.position, end, now + self.charging.warning)
        self.world.charge(self.unit, end)

    def run(self, now: float) -> None:
        """Along the line, until the first player who is in the way."""
        charge = self.charge
        done = min((now - charge.starts_at) * self.charging.speed, charge.length)
        if done <= 0:
            return
        before, here = charge.place(charge.done), charge.place(done)
        charge.done = done
        for foe in self.world.foes_of(self.unit):
            if distance_to_line(foe.position, before, here) <= self.charging.half_width:
                self.charge = None
                self.charges_made = (self.charges_made + 1) % self.charging.in_a_row
                self.busy_until = now + self.after_hit
                self.unit.position = self._place_before(charge, foe)
                self.world.gore(self.unit, foe, now)
                return
        self.unit.position = nearest_tile(here)
        if done >= charge.length:
            self.charge = None
            self.charges_made = (self.charges_made + 1) % self.charging.in_a_row
            if self.charges_made:
                self.busy_until = now + self.turn_time
            else:
                self.busy_until = now + self.charging.dizzy_time + random.uniform(*self.charge_pause)
                self.world.daze(self.unit)

    def _place_before(self, charge: Charge, foe: Unit) -> Tile:
        """Where it stops when it hits somebody: in front of them, not inside."""
        done = charge.done
        while done > 0 and distance(nearest_tile(charge.place(done)), foe.position) < self.stops_before:
            done -= 0.25
        return nearest_tile(charge.place(max(done, 0)))

    # --- Walking ---

    def step_toward(self, tile: Tile, now: float, gait: Gait, avoid: frozenset[Tile] = frozenset()) -> None:
        path = find_path(self.unit.position, tile, self.world.place.blocked | avoid)
        if path:
            self._step(path[0], now, gait)

    def stroll(self, now: float) -> None:
        """One peaceful step, not far from home."""
        direction = random.choice(list(DIRECTION_VECTORS))
        dx, dy = DIRECTION_VECTORS[direction]
        x, y = self.unit.position
        if distance((x + dx, y + dy), self.unit.home) <= STROLL_DISTANCE:
            self._step(direction, now, "walk")

    def _step(self, direction: Direction, now: float, gait: Gait) -> None:
        if self.world.move(self.unit, direction, gait):
            speed = GAITS[self.unit.kind][gait]
            self.arrives_at = max(self.arrives_at, now) + distance((0, 0), DIRECTION_VECTORS[direction]) / speed


def nearest_tile(place: Place) -> Tile:
    return round(place[0]), round(place[1])


def charge_end(
    start: Tile, target: Tile, blocked: frozenset[Tile] = BLOCKED_TILES,
    runs_past: float = CHARGING["boar"].runs_past, shortest: float = CHARGING["boar"].shortest,
) -> Tile | None:
    """Straight through the target and a little farther. None if something is in the way to the target."""
    away = distance(start, target)
    if away == 0:
        return None
    wanted = max(away + runs_past, shortest)
    end, done = None, 0.0
    while done < wanted:
        done = min(done + 0.2, wanted)
        tile = nearest_tile(tuple(a + (b - a) * done / away for a, b in zip(start, target)))
        if tile in blocked or not in_bounds(tile):
            return end if done > away else None
        if tile != start:
            end = tile
    return end


def distance_to_line(point: Place, start: Place, end: Place) -> float:
    """From a point to the nearest place on the line between start and end."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    part = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length if length else 0.0
    part = min(max(part, 0.0), 1.0)
    return hypot(point[0] - start[0] - dx * part, point[1] - start[1] - dy * part)

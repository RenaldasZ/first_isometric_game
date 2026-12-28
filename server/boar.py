"""How a wild boar thinks: graze in peace, and when somebody hits it, scrape the ground and charge.

A charge goes straight to where the player was. Whoever steps aside is safe, and the boar is dizzy for a moment.
"""
import random
from dataclasses import dataclass
from math import hypot

from server.world import Unit, World
from shared.pathfinding import find_path
from shared.units import (
    CHARGE_SPEED, CHARGE_WARNING, CHARGING, RUN_SPEED, SCRAPE_TIME, distance,
)
from shared.world import BLOCKED_TILES, DIRECTION_VECTORS, Tile, in_bounds

STROLL_DISTANCE = 2.5  # tiles from home
STROLL_PAUSE = (5.0, 14.0)  # seconds; most of the time it digs for roots
CHARGES_FROM = 6.0  # tiles; from farther away it runs closer first
RUNS_PAST = 3.0  # tiles behind the player, if it misses
SHORTEST_CHARGE = 4.0
GIVES_UP_AT = 12.0  # tiles from home
LEADER_GIVES_UP_AT = 18.0  # the leader and his helpers fight up to the shore
NOTICES_PAIN = 0.35  # seconds from the first wound until it turns to fight
AFTER_HIT = 1.2  # seconds it stands after it has hit somebody
CHARGE_PAUSE = (0.3, 0.9)  # seconds between coming to its senses and scraping again
TURN_TIME = 0.45  # seconds between two charges, for the one that makes several in a row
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


class Boar:
    """Controls one unit."""

    stops_before = 1.0  # tiles between the middle of its body and the one it has hit

    def __init__(self, world: World, unit: Unit) -> None:
        self.world = world
        self.unit = unit
        self.charge: Charge | None = None
        self.aims_at: str | None = None  # the player for whom it scrapes the ground
        self.busy_until = 0.0
        self.arrives_at = 0.0  # when the current step ends
        self.next_stroll_at = 0.0
        self.is_angry = False
        self.has_backed_off = False  # since the last charge
        self.charging = CHARGING[unit.kind]
        self.charges_made = 0  # since it was dizzy
        self.leader: Unit | None = None  # whom it helps to fight

    def think(self, now: float) -> None:
        if not self.unit.is_alive:
            return
        if self.charge:
            self._run(self.charge, now)
            return
        if self.leader and not (self.leader.is_alive and self.leader.hit_by):
            self._stop_helping()
        if now < self.busy_until or now < self.arrives_at - STEP_HEAD_START:
            return
        target = self._choose_target()
        if target and not self.is_angry:
            self.is_angry = True
            self.busy_until = now + NOTICES_PAIN
        elif target:
            self._fight(target, now)
        elif self.is_angry:
            self._go_home(now)
        elif distance(self.unit.position, self.unit.home) > STROLL_DISTANCE:
            self._step_toward(self.unit.home, now, runs=False)  # its home is in another place now
        elif now >= self.next_stroll_at:
            self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            self._stroll(now)

    def help(self, leader: Unit) -> None:
        """Run to those who fight with the leader."""
        self.leader = leader
        self.unit.hit_by |= leader.hit_by

    def _stop_helping(self) -> None:
        """Without the leader it is not so brave any more."""
        self.leader = None
        self.aims_at = None
        self.unit.hit_by.clear()

    # --- Fighting ---

    def _choose_target(self) -> Unit | None:
        """The one it is aiming at, or the nearest of those who have hit it. It forgets whoever fell or ran away."""
        unit = self.unit
        guarded = self.leader or unit
        gives_up_at = LEADER_GIVES_UP_AT if guarded.kind == "boar_leader" else GIVES_UP_AT
        foes = {
            foe.id: foe for foe in self.world.foes_of(unit) if distance(foe.position, guarded.home) <= gives_up_at
        }
        unit.hit_by.intersection_update(foes)
        if self.aims_at not in foes:
            self.aims_at = None
        nearest = min(foes.values(), key=lambda foe: distance(foe.position, unit.position), default=None)
        return foes.get(self.aims_at, nearest)

    def _fight(self, target: Unit, now: float) -> None:
        is_inside = target.position == self.unit.position  # so near that there is no straight line to them
        end = self._way_out() if is_inside else charge_end(self.unit.position, target.position)
        if is_inside and end and not self.aims_at and not self.has_backed_off:
            self.has_backed_off = True
            self._step_toward(end, now, runs=True)  # to have room; from whoever follows, it charges right there
        elif self.aims_at and end:
            self.aims_at = None
            self.charge = Charge(self.unit.position, end, now + CHARGE_WARNING)
            self.world.charge(self.unit, end)
        elif end and distance(self.unit.position, target.position) <= CHARGES_FROM:
            if now < self.arrives_at:
                return  # finishes the step first
            self.aims_at = target.id
            self.has_backed_off = False
            self.busy_until = now + SCRAPE_TIME
            self.world.scrape(self.unit, target)
        else:
            self.aims_at = None
            self._step_toward(target.position, now, runs=True)

    def _way_out(self) -> Tile | None:
        """The end of a charge from under somebody who stands on the same tile: where there is the most room."""
        x, y = here = self.unit.position
        ends = [charge_end(here, (x + dx, y + dy)) for dx, dy in DIRECTION_VECTORS.values()]
        return max((end for end in ends if end), key=lambda end: distance(here, end), default=None)

    def _run(self, charge: Charge, now: float) -> None:
        done = min((now - charge.starts_at) * CHARGE_SPEED, charge.length)
        if done <= 0:
            return
        before, here = charge.place(charge.done), charge.place(done)
        charge.done = done
        for foe in self.world.foes_of(self.unit):
            if distance_to_line(foe.position, before, here) <= self.charging.half_width:
                self.charge = None
                self.charges_made = (self.charges_made + 1) % self.charging.in_a_row
                self.busy_until = now + AFTER_HIT
                self.unit.position = self._place_before(charge, foe)
                self.world.gore(self.unit, foe, now)
                return
        self.unit.position = nearest_tile(here)
        if done >= charge.length:
            self.charge = None
            self.charges_made = (self.charges_made + 1) % self.charging.in_a_row
            if self.charges_made:
                self.busy_until = now + TURN_TIME
            else:
                self.busy_until = now + self.charging.dizzy_time + random.uniform(*CHARGE_PAUSE)
                self.world.daze(self.unit)

    def _place_before(self, charge: Charge, foe: Unit) -> Tile:
        """Where it stops when it hits somebody: in front of them, not inside."""
        done = charge.done
        while done > 0 and distance(nearest_tile(charge.place(done)), foe.position) < self.stops_before:
            done -= 0.25
        return nearest_tile(charge.place(max(done, 0)))

    # --- Walking ---

    def _go_home(self, now: float) -> None:
        if self.unit.position == self.unit.home:
            self._calm_down()
        else:
            self._step_toward(self.unit.home, now, runs=True)

    def _calm_down(self) -> None:
        self.is_angry = False
        self.charges_made = 0

    def _step_toward(self, tile: Tile, now: float, runs: bool) -> None:
        path = find_path(self.unit.position, tile)
        if path:
            self._step(path[0], now, runs)

    def _stroll(self, now: float) -> None:
        direction = random.choice(list(DIRECTION_VECTORS))
        dx, dy = DIRECTION_VECTORS[direction]
        x, y = self.unit.position
        if distance((x + dx, y + dy), self.unit.home) <= STROLL_DISTANCE:
            self._step(direction, now, runs=False)

    def _step(self, direction, now: float, runs: bool) -> None:
        if self.world.move(self.unit, direction, runs):
            speed = RUN_SPEED if runs else self.unit.stats.speed
            self.arrives_at = max(self.arrives_at, now) + distance((0, 0), DIRECTION_VECTORS[direction]) / speed


def nearest_tile(place: Place) -> Tile:
    return round(place[0]), round(place[1])


def charge_end(start: Tile, target: Tile) -> Tile | None:
    """Straight through the target and a little farther. None if something is in the way to the target."""
    away = distance(start, target)
    if away == 0:
        return None
    wanted = max(away + RUNS_PAST, SHORTEST_CHARGE)
    end, done = None, 0.0
    while done < wanted:
        done = min(done + 0.2, wanted)
        tile = nearest_tile(tuple(a + (b - a) * done / away for a, b in zip(start, target)))
        if tile in BLOCKED_TILES or not in_bounds(tile):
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

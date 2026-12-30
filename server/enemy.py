"""How a cyclops thinks: come out of the sea, stroll around, chase the players he came for, go back."""
import random
from collections.abc import Iterable
from math import inf

from server.world import Unit, World
from shared.pathfinding import find_path
from shared.units import HP_FOR_EACH_HELPER, ROAR_TIME, distance, in_reach
from shared.world import DIRECTION_VECTORS, Tile

CYCLOPS_HOME: Tile = (15, 10)  # the place on the island that he wants
LANDING_TILE: Tile = (14, 0)  # where he comes out of the water, between two columns
SEA_TILE: Tile = (14, -13)  # deep water, straight north of the landing
FAR_IN_THE_SEA = -6  # y; there he still has a long way to go

SEES_PLAYERS_AT = 5.0  # tiles
GIVES_UP_AT = 8.0  # tiles from home; the beach and Aithra are farther, so they are safe
STROLL_DISTANCE = 3.0
FIRST_SLAM = 2.5  # seconds after the first blow, so the easier one is seen first
SLAM_PAUSE = (6.0, 8.0)  # seconds between blows to the ground
ANGRY_SLAM_PAUSE = (3.5, 5.0)
STROLL_PAUSE = (1.5, 4.0)  # seconds, shortest and longest

# Each step is announced a little before the last one ends, so clients never see a pause.
STEP_HEAD_START = 0.12


class Enemy:
    """Controls one unit."""

    def __init__(self, world: World, unit: Unit) -> None:
        self.world = world
        self.unit = unit
        self.target_id: str | None = None
        self.is_going_home = False
        self.is_coming = unit.position != unit.home  # has not reached his place yet
        self.is_wanted = True  # False sends him back into the sea
        self.arrives_at = 0.0  # when the current step ends
        self.next_stroll_at = 0.0
        self.next_slam_at: float | None = None  # not known until the fight starts
        self.has_landed = not self.is_coming
        self.was_angry = False

    def think(self, now: float) -> None:
        unit = self.unit
        if not unit.is_alive:
            self.target_id = None
            self.is_going_home = False
            return
        if unit.strike or now < unit.knocked_until or now < self.arrives_at - STEP_HEAD_START:
            return
        if unit.position[1] < LANDING_TILE[1]:
            self._wade(now)
            return
        if not self.has_landed or (unit.is_enraged and not self.was_angry):
            self.has_landed = True
            self.was_angry = unit.is_enraged
            self.world.roar(unit, now)
            self.arrives_at = now + ROAR_TIME  # stands still
            return

        target = self._choose_target()
        if target:
            if not in_reach(unit.stats, unit.position, target.position):
                self._step_toward(target.position, now)
            elif now >= max(unit.next_attack_at, self.arrives_at):
                self._strike(target, now)
        elif not self.is_wanted:
            self._leave(now)
        elif self.is_going_home or self.is_coming:
            if unit.position == unit.home:
                if self.is_going_home:
                    self._rest()
                self.is_going_home = self.is_coming = False
            else:
                self._step_toward(unit.home, now)
        elif now >= self.next_stroll_at:
            if unit.hit_by:
                self._rest()  # nobody is near, whoever has hit him
            self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            self._stroll(now)

    @property
    def is_far_in_the_sea(self) -> bool:
        """Whoever looks at him now will still see how he comes out of the water."""
        return self.unit.position[1] <= FAR_IN_THE_SEA

    @property
    def is_gone(self) -> bool:
        return self.unit.position == SEA_TILE

    def _choose_target(self) -> Unit | None:
        unit = self.unit
        if not self.is_coming and distance(unit.position, unit.home) > GIVES_UP_AT:
            self.is_going_home = True
        if self.is_coming or self.is_going_home:  # does not chase anyone, but strikes those who stand in his way
            self.target_id = None
            near = [u for u in self.world.foes_of(unit) if in_reach(unit.stats, unit.position, u.position)]
            return min(near, key=lambda u: distance(u.position, unit.position), default=None)

        current = self.world.units.get(self.target_id) if self.target_id else None
        if current and current.is_alive:
            return current

        players = [
            u for u in self.world.foes_of(unit) if distance(u.position, unit.position) <= SEES_PLAYERS_AT
        ]
        nearest = min(players, key=lambda u: distance(u.position, unit.position), default=None)
        if self.target_id and not nearest:
            self.is_going_home = True  # the fight is over
        self.target_id = nearest.id if nearest else None
        return nearest

    def _strike(self, target: Unit, now: float) -> None:
        if self.next_slam_at is None:
            self.next_slam_at = now + FIRST_SLAM
        if now >= self.next_slam_at:
            self.next_slam_at = now + random.uniform(*(ANGRY_SLAM_PAUSE if self.unit.is_enraged else SLAM_PAUSE))
            self.world.slam(self.unit, now)
        else:
            self.world.attack(self.unit, target.id, now)

    def _rest(self) -> None:
        """The fight is over. His wounds heal slowly, so whoever comes back soon has less left to do."""
        self.unit.hit_by.clear()
        self.next_slam_at = None
        self.was_angry = self.unit.is_enraged

    def _leave(self, now: float) -> None:
        if self.unit.position == LANDING_TILE:
            self._wade(now)
        else:
            self._step_toward(LANDING_TILE, now)

    def _wade(self, now: float) -> None:
        if self.is_wanted:
            self.world.wade(self.unit, "down")
        elif not self.is_gone:
            self.is_coming = True  # if somebody needs him again
            self.world.wade(self.unit, "up")
        else:
            return
        self._walk_time(1, now)

    def _step_toward(self, tile: Tile, now: float) -> None:
        path = find_path(self.unit.position, tile)
        if path:
            self._step(path[0], now)

    def _stroll(self, now: float) -> None:
        direction = random.choice(list(DIRECTION_VECTORS))
        dx, dy = DIRECTION_VECTORS[direction]
        x, y = self.unit.position
        if distance((x + dx, y + dy), self.unit.home) <= STROLL_DISTANCE:
            self._step(direction, now)

    def _step(self, direction, now: float) -> None:
        if self.world.move(self.unit, direction):
            self._walk_time(distance((0, 0), DIRECTION_VECTORS[direction]), now)

    def _walk_time(self, length: float, now: float) -> None:
        self.arrives_at = max(self.arrives_at, now) + length / self.unit.stats.speed


def add_cyclops(world: World, tile: Tile = CYCLOPS_HOME, came_for: Iterable[str] = ()) -> Enemy:
    """This one never comes back to life: another one comes instead, see server/invasion.py.

    came_for: ids of the players he wants to find.
    """
    came_for = set(came_for)
    unit = Unit("cyclops", home=CYCLOPS_HOME, respawn_time=inf, appears_at=tile,
                extra_hp=HP_FOR_EACH_HELPER * max(len(came_for) - 1, 0), came_for=came_for)
    return Enemy(world, world.add(unit))

"""How enemies think: stroll around home, chase players who come close, attack, give up and go back."""
import random

from server.world import Unit, World
from shared.pathfinding import find_path
from shared.units import distance, in_reach
from shared.world import DIRECTION_VECTORS, Tile

CYCLOPS_HOME: Tile = (15, 10)
CYCLOPS_RESPAWN = 10.0  # seconds

SEES_PLAYERS_AT = 5.0  # tiles
GIVES_UP_AT = 8.0  # tiles from home; the beach and Aithra are farther, so they are safe
STROLL_DISTANCE = 3.0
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
        self.arrives_at = 0.0  # when the current step ends
        self.next_stroll_at = 0.0

    def think(self, now: float) -> None:
        unit = self.unit
        if not unit.is_alive:
            self.target_id = None
            self.is_going_home = False
            return
        if unit.strike or now < self.arrives_at - STEP_HEAD_START:
            return

        target = self._choose_target()
        if target:
            if not in_reach(unit.kind, unit.position, target.position):
                self._step_toward(target.position, now)
            elif now >= max(unit.next_attack_at, self.arrives_at):
                self.world.attack(unit, target.id, now)
        elif self.is_going_home:
            if unit.position == unit.home:
                self.is_going_home = False
                self.world.set_hp(unit, unit.stats.max_hp)
            else:
                self._step_toward(unit.home, now)
        elif now >= self.next_stroll_at:
            self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            self._stroll(now)

    def _choose_target(self) -> Unit | None:
        unit = self.unit
        if distance(unit.position, unit.home) > GIVES_UP_AT:
            self.is_going_home = True
        if self.is_going_home:
            self.target_id = None
            return None

        current = self.world.units.get(self.target_id) if self.target_id else None
        if current and current.is_alive:
            return current

        players = [
            u for u in self.world.units.values()
            if u.kind == "player" and u.is_alive and u.is_armed  # empty hands are no threat to him
            and distance(u.position, unit.position) <= SEES_PLAYERS_AT
        ]
        nearest = min(players, key=lambda u: distance(u.position, unit.position), default=None)
        if self.target_id and not nearest:
            self.is_going_home = True  # the fight is over
        self.target_id = nearest.id if nearest else None
        return nearest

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
            length = distance((0, 0), DIRECTION_VECTORS[direction])
            self.arrives_at = max(self.arrives_at, now) + length / self.unit.stats.speed


def add_cyclops(world: World) -> Enemy:
    unit = world.add(Unit("cyclops", home=CYCLOPS_HOME, respawn_time=CYCLOPS_RESPAWN))
    return Enemy(world, unit)

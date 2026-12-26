from collections import deque
from math import hypot

from shared.profile import Profile
from shared.units import Kind, Stats, stats_of
from shared.world import DIRECTION_VECTORS, PITCHFORK_TILE, Direction, Tile

NEXT_STEP_DISTANCE = 0.5  # tiles left to walk when the next step may already be chosen
CATCH_UP_DISTANCE = 2.2  # tiles behind at which a unit starts to walk faster
CATCH_UP_SPEED = 1.3


class Unit:
    """A player or an enemy as seen by this client.

    `tile` is where the unit is, `position` is where it is drawn. The drawn position visits
    every tile in turn. New steps are added before the last one is finished, so walking never
    pauses between tiles, even for units seen over the network.
    """

    def __init__(
        self, tile: Tile, direction: Direction = "down", kind: Kind = "player",
        hp: int | None = None, profile: Profile | None = None, is_armed: bool = True,
    ) -> None:
        self.kind = kind
        self.profile = profile
        self.is_armed = is_armed  # new players have empty hands
        self.stats: Stats = stats_of(kind, profile)
        self.hp = self.stats.max_hp if hp is None else hp
        self.tile = tile
        self.position: tuple[float, float] = tile
        self.looks_toward: tuple[float, float] = DIRECTION_VECTORS[direction]
        self.attacks_made = 0  # the drawn character plays an attack whenever this grows
        self.strokes_made = 0  # the same, but for peaceful work with the pitchfork
        self.picks_made = 0  # and for pulling out vegetables
        self._steps: deque[Tile] = deque()

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def is_moving(self) -> bool:
        return bool(self._steps)

    @property
    def is_ready_for_step(self) -> bool:
        return self._distance_left() <= NEXT_STEP_DISTANCE

    def move_to(self, tile: Tile) -> None:
        self.tile = tile
        self._steps.append(tile)

    def correct(self, tile: Tile) -> None:
        """Forget the planned steps and walk straight to where the server says we are."""
        self._steps.clear()
        self.move_to(tile)

    def attack(self, target: "Unit") -> None:
        self.look_at(target)
        self.attacks_made += 1

    def rake(self, tile: Tile) -> None:
        self._look_toward(tile)
        self.strokes_made += 1

    def pick(self, tile: Tile) -> None:
        self._look_toward(tile)
        self.picks_made += 1

    def take_pitchfork(self) -> None:
        self._look_toward(PITCHFORK_TILE)
        self.is_armed = True

    def look_at(self, other: "Unit") -> None:
        self._look_toward(other.position)

    def _look_toward(self, place: tuple[float, float]) -> None:
        dx, dy = place[0] - self.position[0], place[1] - self.position[1]
        if dx or dy:
            self.looks_toward = (dx, dy)

    def update(self, delta_time: float) -> None:
        """Walk along the planned steps at a constant speed."""
        distance = self.stats.speed * delta_time
        if self._distance_left() > CATCH_UP_DISTANCE:
            distance *= CATCH_UP_SPEED

        while self._steps and distance > 0:
            tile = self._steps[0]
            x, y = self.position
            dx, dy = tile[0] - x, tile[1] - y
            to_tile = hypot(dx, dy)
            if to_tile:
                self.looks_toward = (dx, dy)
            if to_tile > distance:
                self.position = (x + dx / to_tile * distance, y + dy / to_tile * distance)
                return
            self.position = tile
            distance -= to_tile
            self._steps.popleft()

    def _distance_left(self) -> float:
        total = 0.0
        x, y = self.position
        for tile in self._steps:
            total += hypot(tile[0] - x, tile[1] - y)
            x, y = tile
        return total

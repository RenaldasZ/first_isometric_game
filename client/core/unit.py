import time
from collections import deque
from dataclasses import dataclass, replace
from math import hypot, sqrt
from typing import Literal

from shared.bull_leap import FALLS_FOR, STANDS_UP
from shared.forest import BEE_TREE
from shared.profile import Profile
from shared.units import GIFTS, Kind, Stats, Weapon, is_enraged, stats_of
from shared.world import DIRECTION_VECTORS, HEAVE_TILE, PITCHFORK_TILE, SHELL_TILE, Direction, Tile

NEXT_STEP_DISTANCE = 0.5  # tiles left to walk when the next step may already be chosen
SLOWEST_PACE = 0.2  # of the full speed, at the very end of the way
CATCH_UP_DISTANCE = 2.2  # tiles behind at which a unit starts to walk faster
CATCH_UP_SPEED = 1.3
PUSH_TIME = 0.55  # seconds in which the wave throws somebody back
TOSSED_FOR = 2.4  # seconds until somebody whom the bull has thrown is on their feet again
SPEECH_TIME, LETTER_TIME = 4.0, 0.06  # seconds a message stays over the head: any, and more for every letter


@dataclass
class Leap:
    """Over the running bull. Places are on the map."""

    start: tuple[float, float]
    over: tuple[float, float]  # where the bull is under the player
    end: Tile
    meets_in: float  # seconds
    age: float = 0.0

    @property
    def is_over(self) -> bool:
        return self.age >= self.meets_in + FALLS_FOR + STANDS_UP

    def place(self) -> tuple[float, float]:
        falls = self.age > self.meets_in
        start, end = (self.over, self.end) if falls else (self.start, self.over)
        part = min((self.age - self.meets_in) / FALLS_FOR, 1) if falls else self.age / self.meets_in
        return start[0] + (end[0] - start[0]) * part, start[1] + (end[1] - start[1]) * part


class Unit:
    """A player or an enemy as seen by this client.

    `tile` is where the unit is, `position` is where it is drawn. The drawn position visits
    every tile in turn. New steps are added before the last one is finished, so walking never
    pauses between tiles, even for units seen over the network.
    """

    def __init__(
        self, tile: Tile, direction: Direction = "down", kind: Kind = "player",
        hp: int | None = None, profile: Profile | None = None, weapon: Weapon | None = "pitchfork",
        max_hp: int | None = None, level: int = 1,
    ) -> None:
        """max_hp is only needed for someone who is stronger than others of the same kind."""
        self.kind = kind
        self.profile = profile
        self.weapon = weapon  # new players have empty hands
        self.level = level
        self.stats: Stats = stats_of(kind, profile, level, weapon)
        if max_hp:
            self.stats = replace(self.stats, max_hp=max_hp)
        self.hp = self.stats.max_hp if hp is None else hp
        self.tile = tile
        self.position: tuple[float, float] = tile
        self.looks_toward: tuple[float, float] = DIRECTION_VECTORS[direction]
        self.attacks_made = 0  # the drawn character plays an attack whenever this grows
        self.skills_made = 0  # the same for the strong blows, see shared/skills.py
        self.skill_slot = 0  # which of them was the last one: 0, 1 or WAVE_SLOT
        self.pushes_made = 0  # how many times the wave has thrown it back
        self.attack_distance = 0.0  # tiles to whoever is attacked
        self.strokes_made = 0  # the same, but for peaceful work with the pitchfork
        self.picks_made = 0  # and for pulling out vegetables
        self.gathers_made = 0  # and for feathers and wax
        self.gathered: Literal["feather", "wax", "fleece"] = "feather"  # which of them was the last one
        self.stings_made = 0  # how many times bees have stung
        self.blows_made = 0  # and for blowing into the seashell
        self.heaves_made = 0  # and for trying to lift the stone
        self.lifts_made = 0  # and for really lifting it
        self.leaps_made = 0  # over the bull
        self.last_leap: Leap | None = None
        self.hurries_made = 0  # how many times they tried to leap too early
        self.tosses_made = 0  # how many times the bull has thrown them
        self.tossed_for: float | None = None  # seconds since then; None = on their feet
        self.came_for: set[str] = set()  # ids of the players for whom a cyclops came, or whom a pack hunts
        self.slams_made = 0  # and for what only a cyclops does
        self.roars_made = 0
        self.added_hp = 0  # HP that came or went without a wound, see change_strength
        self.pace = 0.0  # 0 = stands, 1 = moves at full speed
        self._steps: deque[Tile] = deque()
        self._flight: tuple[tuple[float, float], float] | None = None  # thrown by the wave: from where, and seconds since then
        self._words = ""  # the last message
        self._silent_at = 0.0  # when it disappears

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def words(self) -> str:
        """The message that is over the head now."""
        return self._words if time.monotonic() < self._silent_at else ""

    def say(self, words: str) -> None:
        self._words = words
        self._silent_at = time.monotonic() + SPEECH_TIME + LETTER_TIME * len(words)

    @property
    def is_armed(self) -> bool:
        return self.weapon is not None

    @property
    def is_enraged(self) -> bool:
        return is_enraged(self.kind, self.hp, self.stats.max_hp)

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

    def stand_at(self, place: tuple[float, float]) -> None:
        """Be there at once, without walking."""
        self._steps.clear()
        self.tile = self.position = place
        self.pace = 0.0

    def push_to(self, tile: Tile) -> None:
        """The wave throws it back."""
        self._steps.clear()
        self.tile = tile
        self._flight = self.position, 0.0
        self.pushes_made += 1

    @property
    def is_leaping(self) -> bool:
        return self.last_leap is not None and not self.last_leap.is_over

    @property
    def is_down(self) -> bool:
        """The bull has thrown them, and they are not on their feet yet."""
        return self.tossed_for is not None

    def leap(self, way: tuple[float, float], over: tuple[float, float], end: Tile, meets_in: float) -> None:
        self._steps.clear()
        self.tile = end
        self.looks_toward = way
        self.last_leap = Leap(self.position, over, end, meets_in)
        self.leaps_made += 1

    def toss(self, way: tuple[float, float], tile: Tile) -> None:
        """way: where the bull runs. They fall with their face to it."""
        self._steps.clear()
        self.tile = tile
        self.looks_toward = (-way[0], -way[1])
        self._flight = self.position, 0.0
        self.tossed_for = 0.0
        self.tosses_made += 1

    def _leap_on(self, delta_time: float) -> bool:
        """Are they busy with the bull? Steps wait until they are on their feet."""
        if self.tossed_for is not None:
            self.tossed_for += delta_time
            self._fly(delta_time)
            self.pace = 0.0
            if self.tossed_for >= TOSSED_FOR:
                self.tossed_for = None
            return True
        if not self.is_leaping:
            return False
        self.last_leap.age += delta_time
        self.position = self.last_leap.place()
        self.pace = 1.0 if self.last_leap.age < self.last_leap.meets_in else 0.0
        return True

    def _fly(self, delta_time: float) -> bool:
        """Is it still being thrown? It slides quickly at first, and then slower."""
        if not self._flight:
            return False
        start, age = self._flight
        age += delta_time
        left = max(1 - age / PUSH_TIME, 0) ** 2
        self.position = tuple(end + (begin - end) * left for begin, end in zip(start, self.tile))
        self._flight = (start, age) if left else None
        self.pace = 0.0
        return True

    def attack(self, target: "Unit") -> None:
        self.look_at(target)
        self.attack_distance = hypot(target.position[0] - self.position[0], target.position[1] - self.position[1])
        self.attacks_made += 1

    def use_skill(self, slot: int, way: tuple[float, float]) -> None:
        self.looks_toward = way
        self.skill_slot = slot
        self.skills_made += 1

    def rake(self, tile: Tile) -> None:
        self._look_toward(tile)
        self.strokes_made += 1

    def pick(self, tile: Tile) -> None:
        self._look_toward(tile)
        self.picks_made += 1

    def gather(self) -> None:
        """The feather is always on the right side of the tile."""
        self.looks_toward = (1, 0)
        self.gathered = "feather"
        self.gathers_made += 1

    def pick_up_fleece(self) -> None:
        """It lies in front of the player."""
        self.gathered = "fleece"
        self.gathers_made += 1

    def take_wax(self) -> None:
        self._look_toward(BEE_TREE)
        self.gathered = "wax"
        self.gathers_made += 1

    def blow(self) -> None:
        self._look_toward(SHELL_TILE)
        self.blows_made += 1

    def heave(self) -> None:
        self._look_toward((HEAVE_TILE[0], HEAVE_TILE[1] - 1))
        self.heaves_made += 1

    def lift(self) -> None:
        """Lift the stone and take the gift from under it."""
        self._look_toward((HEAVE_TILE[0], HEAVE_TILE[1] - 1))
        self.weapon = GIFTS[self.profile.keepsake]
        self.stats = stats_of(self.kind, self.profile, self.level, self.weapon)
        self.lifts_made += 1

    def take_pitchfork(self) -> None:
        self._look_toward(PITCHFORK_TILE)
        self.weapon = "pitchfork"

    def reach_level(self, level: int, hp: int) -> None:
        self.level = level
        self.stats = stats_of(self.kind, self.profile, level, self.weapon)
        self.hp = hp

    def change_strength(self, hp: int, max_hp: int) -> None:
        """More or fewer players fight with this enemy now."""
        self.added_hp += hp - self.hp
        self.hp = hp
        self.stats = replace(self.stats, max_hp=max_hp)

    def look_at(self, other: "Unit") -> None:
        self._look_toward(other.position)

    def _look_toward(self, place: tuple[float, float]) -> None:
        dx, dy = place[0] - self.position[0], place[1] - self.position[1]
        if dx or dy:
            self.looks_toward = (dx, dy)

    def update(self, delta_time: float) -> None:
        """Walk along the planned steps, and slow down before the end."""
        if self._leap_on(delta_time):
            return
        if self._fly(delta_time):
            return
        self.pace = self._planned_pace()
        distance = self.stats.speed * self.pace * delta_time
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

    def _planned_pace(self) -> float:
        """Someone who keeps running gets the next step in time. If it has not come, this is the end of the way."""
        if not self._steps:
            return 0.0
        if self.kind != "player":
            return 1.0  # the steps of enemies come one at a time, so their end is not known
        return min(1.0, max(SLOWEST_PACE, sqrt(self._distance_left() / NEXT_STEP_DISTANCE)))

    def _distance_left(self) -> float:
        total = 0.0
        x, y = self.position
        for tile in self._steps:
            total += hypot(tile[0] - x, tile[1] - y)
            x, y = tile
        return total

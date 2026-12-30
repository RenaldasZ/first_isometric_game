"""How a player flies over the bull, or lies on the sand after it. The movements are made by tools/hero_leap.py."""
from ursina import Vec3, clamp, time

from client.world.bodies import show_moment
from client.world.effects import STEP_DUST, Flying
from client.world.sounds import sounds

MEETS, LANDS, ENDS = 0.625, 1.25, 1.9  # seconds of the movement "leap": the bull is under the player, the feet are on the sand
TAKES_OFF = 0.21
BACK_LANDS, TOSSED_ENDS = 0.46, 2.5  # the same for "tossed"
STARTS_IN, STOPS_IN = 0.08, 0.22  # seconds in which the movement takes over from the others, and gives way


class Leap:
    """A part of a Character."""

    def __init__(self, character) -> None:
        self.character = character
        self.seen_leaps, self.seen_tosses = character.unit.leaps_made, character.unit.tosses_made
        self.leap_amount = self.tossed_amount = 0.0
        self.leap_time = self.tossed_time = 99.0  # the moment of each movement; less than 0 = still runs to meet the bull

    @property
    def amounts(self) -> tuple[tuple[str, float], ...]:
        return ("leap", self.leap_amount), ("tossed", self.tossed_amount)

    @property
    def is_in_air(self) -> bool:
        return self.leap_amount > 0 and TAKES_OFF < self.leap_time < LANDS

    def move(self) -> None:
        """Choose the moment of every movement. Call it before they are blended."""
        unit, body = self.character.unit, self.character.body
        before, self.leap_time = self.leap_time, self.leap_time + time.dt
        if unit.leaps_made != self.seen_leaps:
            self.seen_leaps = unit.leaps_made
            before = self.leap_time = MEETS - unit.last_leap.meets_in
            sounds.play("whoosh", self.character.position, loudness=0.6, pitch=0.8, after=max(TAKES_OFF - self.leap_time, 0))
        if before < LANDS <= self.leap_time and self.leap_amount > 0:
            Flying(STEP_DUST, self.character.position)
            sounds.play("step", self.character.position, loudness=2.5, pitch=0.85)
        leaps = 0 <= self.leap_time < ENDS - STOPS_IN and unit.is_alive and not (unit.is_moving and not unit.is_leaping)
        self.leap_amount = _nearer(self.leap_amount, leaps)
        if self.leap_amount > 0:
            show_moment(body, "leap", max(self.leap_time, 0))

        before, self.tossed_time = self.tossed_time, self.tossed_time + time.dt
        if unit.tosses_made != self.seen_tosses:
            self.seen_tosses = unit.tosses_made
            before = self.tossed_time = 0.0
        if before < BACK_LANDS <= self.tossed_time and self.tossed_amount > 0:
            Flying(STEP_DUST, self.character.position + Vec3(0, 0.05, 0))
            sounds.play("fall", self.character.position)
        self.tossed_amount = _nearer(self.tossed_amount, self.tossed_time < TOSSED_ENDS - STOPS_IN and unit.is_alive)
        if self.tossed_amount > 0:
            show_moment(body, "tossed", self.tossed_time)


def _nearer(amount: float, is_wanted: bool) -> float:
    return clamp(amount + (time.dt / STARTS_IN if is_wanted else -time.dt / STOPS_IN), 0, 1)

"""Amphitrite lifts the ring of Minos on her open hand, and it floats through the water to the player."""
import random

from ursina import Entity, Vec3, clamp, scene, time

from client.world.bodies import show_moment
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.effects import GLINT, Flying
from client.world.minoan import make_seal_ring
from client.world.sounds import sounds

# Seconds into the movement; see GIVE_KEYS in tools/amphitrite_moves.py.
APPEARS, LEAVES_HAND, ARRIVES, OVER_AT = (0.55, 0.95), 2.55, 3.95, 4.60
MIXES_IN = 0.3
ABOVE_PALM = 0.035  # tiles
IN_HAND, IN_WATER = 2.2, 4.0  # times bigger than on a finger, or nobody would see it
GLINTS_EVERY = 0.07
VIEW = 3.6  # tiles from top to bottom


def _part(now: float, start: float, end: float) -> float:
    part = clamp((now - start) / (end - start), 0, 1)
    return part * part * (3 - 2 * part)


class RingGift:
    view = VIEW

    def __init__(self, giver: Character) -> None:
        self.giver = giver
        self.taker: Character | None = None
        self.age: float | None = None  # seconds; None = not now
        self.ring: Entity | None = None
        self._left = Vec3(0, 0, 0)  # where the ring was when it left the hand
        self._next_glint = 0.0

    @property
    def is_on(self) -> bool:
        return self.age is not None

    @property
    def looks_at(self) -> tuple[float, float]:
        (x, y), (other_x, other_y) = self.giver.unit.position, self.taker.unit.position
        return x + (other_x - x) * 0.45 + 0.15, y + (other_y - y) * 0.45 + 0.15

    def begin(self, taker: Character) -> None:
        self.age, self.taker, self._next_glint = 0.0, taker, LEAVES_HAND

    def refresh(self) -> None:
        """Call it before the figure of Amphitrite moves."""
        if self.age is None:
            return
        self.age += time.dt
        show_moment(self.giver.body, "give_ring", self.age)
        self.giver.acting = {"give_ring": _part(min(self.age, OVER_AT - self.age), 0, MIXES_IN)}
        if APPEARS[0] <= self.age < ARRIVES:
            self._move_ring()
        elif self.ring:
            destroy_all(self.ring)
            self.ring = None
            sounds.play("gift", loudness=0.35)
        if self.age >= OVER_AT:
            self.stop()

    def _move_ring(self) -> None:
        if not self.ring:
            self.ring = make_seal_ring(scene)
        palm = Vec3(*scene.getRelativePoint(self.giver.hand, (0, 0, 0))) + Vec3(0, ABOVE_PALM, 0)
        part = _part(self.age, LEAVES_HAND, ARRIVES)
        if part == 0:
            self._left = palm
        hand = Vec3(*scene.getRelativePoint(self.taker.hand, (0, 0, 0)))
        up = 0.30 * 4 * part * (1 - part)
        self.ring.position = self._left + (hand - self._left) * part + Vec3(0, up, 0)
        floats = _part(self.age, LEAVES_HAND, LEAVES_HAND + 0.4) * (1 - _part(self.age, ARRIVES - 0.35, ARRIVES))
        self.ring.setScale((IN_HAND + (IN_WATER - IN_HAND) * floats) * max(_part(self.age, *APPEARS), 0.01))
        self.ring.rotation = Vec3(62 + 30 * part, self.age * 70, 0)
        if self.age >= self._next_glint:
            self._next_glint = self.age + GLINTS_EVERY
            Flying(GLINT, self.ring.position + Vec3(random.uniform(-0.03, 0.03), 0, 0))

    def stop(self) -> None:
        """Also when something interrupts it."""
        if self.ring:
            destroy_all(self.ring)
            self.ring = None
        if self.age is not None:
            self.giver.acting = {"give_ring": 0.0}
        self.age = None

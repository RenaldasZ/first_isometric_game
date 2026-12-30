"""Minos gets his ring back: he turns it in his fingers for a long time and puts it on again.

It is the movement of the throw, played backward from the moment when he looks at the ring.
"""
from math import sin

from ursina import Vec3, scene, time

from client.scenes.ring_throw import IN_FLIGHT, LETS_FINGER_GO, NEAR_VIEW, RingThrow, _part
from client.world.bodies import follow_joint, show_moment
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.effects import GLINT, Flying
from client.world.minoan import make_seal_ring
from client.world.sounds import sounds

LOOKS, TURNS_IT = 3.10, 0.28  # the moment of the throw when he looks at it, and how much his hands move around that moment
FLIES, CATCHES = 0.55, 1.10  # seconds: when the player throws the ring to him, and when he has it
PUTS_ON, IS_ON, OVER_AT = 4.6, 6.9, 7.6
MIXES_IN = 0.45
ABOVE_HAND, SHOWN = 0.055, 3.0  # tiles over the half closed hand, and times bigger than on the finger, or nobody would see it
GLINTS_EVERY = 0.03


class RingReturn(RingThrow):
    def __init__(self, minos: Character) -> None:
        super().__init__(minos)
        self.giver: Character | None = None

    @property
    def view(self) -> float:
        return NEAR_VIEW

    @property
    def looks_at(self) -> tuple[float, float]:
        x, y = self.minos.unit.position
        return x + 0.1, y + 0.1

    def begin(self, giver: Character) -> None:
        self.age, self.is_gone, self.giver, self._next_glint = 0.0, True, giver, 0.0
        self._joints = {name: follow_joint(self.minos.body, name) for name in self.fingertips}

    @property
    def moment(self) -> float:
        """Of the throw."""
        if self.age < PUTS_ON:
            calm = _part(self.age, CATCHES, CATCHES + 0.5) * (1 - _part(self.age, PUTS_ON - 0.5, PUTS_ON))
            return LOOKS + TURNS_IT * sin((self.age - CATCHES) * 2.6) * calm
        return LOOKS + (LETS_FINGER_GO - LOOKS) * _part(self.age, PUTS_ON, IS_ON) - LETS_FINGER_GO * _part(self.age, IS_ON, OVER_AT)

    def refresh(self) -> None:
        if self.age is None:
            return
        self.age += time.dt
        show_moment(self.minos.body, "throw_ring", self.moment)
        self.minos.acting = {"throw_ring": _part(min(self.age, OVER_AT - self.age), 0, MIXES_IN)}
        if FLIES <= self.age < IS_ON:
            self._show_ring()
        elif self.ring:
            destroy_all(self.ring)
            self.ring, self.is_gone = None, False
        if self.age >= OVER_AT:
            self.stop()

    def _show_ring(self) -> None:
        if not self.ring:
            self.ring = make_seal_ring(scene)
        self._hold_ring(self.moment)
        shown = 1 - _part(self.age, PUTS_ON, PUTS_ON + 0.9)
        self.ring.position += Vec3(0, ABOVE_HAND * shown, 0)
        self.ring.setScale(1 + (SHOWN - 1) * shown)
        turning = 240 * sin((self.age - CATCHES) * 1.3) * (1 - _part(self.age, PUTS_ON - 0.5, PUTS_ON))
        self.ring.rotation = Vec3(60, self.minos.rotation_y + turning, 0)
        part = (self.age - FLIES) / (CATCHES - FLIES)
        if part < 1:  # a short throw from hand to hand
            start, end = Vec3(*scene.getRelativePoint(self.giver.hand, (0, 0, 0))), Vec3(*self.ring.position)
            self.ring.position = start + (end - start) * part + Vec3(0, 0.45 * 4 * part * (1 - part), 0)
            self.ring.rotation = Vec3(700 * part, 200 * part, 0)
            self.ring.setScale(IN_FLIGHT + (SHOWN - IN_FLIGHT) * part ** 3)
            if self.age >= self._next_glint:
                self._next_glint = self.age + GLINTS_EVERY
                Flying(GLINT, self.ring.position)
        elif self.age - time.dt < CATCHES:
            sounds.play("step", self.ring.position, loudness=0.10, pitch=1.9)

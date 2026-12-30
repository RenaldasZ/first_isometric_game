"""Minos pulls the ring off his finger, looks at it, turns to the window and throws the ring into the sea."""
import random
from math import atan2, cos, pi, sin

from ursina import Entity, Vec3, clamp, scene, time

from client.world.bodies import follow_joint, let_go, show_moment
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.effects import GLINT, Flying
from client.world.minoan import make_seal_ring
from client.world.sounds import sounds
from client.world.throne_hall import LEFT, WINDOWS

# Seconds into the movement; see THROW_RING_KEYS in tools/minos_moves.py.
LETS_FINGER_GO, IN_OTHER_HAND, LETS_GO_AT, OVER_AT = 1.02, 2.25, 4.37, 5.85
TURNS, TURNS_BACK = (3.25, 4.05), (5.15, 5.80)
MIXES_IN = 0.3  # seconds between the usual standing and this movement
FLIES_FOR, GRAVITY = 1.0, 9.8
THROUGH = Vec3(LEFT, 2.05, -(WINDOWS[0] + 0.37))  # beside the post in the middle of the window
FALLS_FOR = 0.5  # seconds after the window, before nobody can see it
SPLASH_AFTER = 1.1  # seconds after the window
GLINTS_EVERY = 0.018
IN_HAND, IN_FLIGHT = 1.7, 4.5  # times bigger than on the finger, or nobody would see it
FINGERTIPS = [f"{side}Hand{finger}4" for side in ("Left", "Right") for finger in ("Index", "Thumb")]
# The camera comes near his hands, and then shows him together with the window. In tiles.
NEAR_VIEW, WIDE_VIEW = 2.9, 9.2
GOES_WIDE = (3.1, 4.2)


def _part(now: float, start: float, end: float) -> float:
    part = clamp((now - start) / (end - start), 0, 1)
    return part * part * (3 - 2 * part)


class RingThrow:
    fingertips = FINGERTIPS

    def __init__(self, minos: Character) -> None:
        self.minos = minos
        self.age: float | None = None  # seconds; None = he does not do it now
        self.is_gone = False  # the ring is not on his finger any more
        self.ring: Entity | None = None
        self._joints: dict[str, object] = {}
        self._looked = 0.0  # radians; where he looked before
        self._start = Vec3(0, 0, 0)
        self._next_glint = 0.0

    @property
    def is_on(self) -> bool:
        return self.age is not None

    @property
    def view(self) -> float:
        return NEAR_VIEW + (WIDE_VIEW - NEAR_VIEW) * _part(self.age, *GOES_WIDE)

    @property
    def looks_at(self) -> tuple[float, float]:
        x, y = self.minos.unit.position
        part = _part(self.age, *GOES_WIDE)
        return x + 0.1 + ((LEFT - x) * 0.52) * part, y + 0.1 + (0.4 * part)

    def begin(self) -> None:
        x, y = self.minos.unit.looks_toward
        self.age, self._looked, self.is_gone, self._next_glint = 0.0, atan2(x, y), False, LETS_GO_AT
        self._joints = {name: follow_joint(self.minos.body, name) for name in self.fingertips}

    def refresh(self) -> None:
        """Call it before the figure of Minos moves."""
        if self.age is None:
            return
        self.age += time.dt
        body = self.minos.body
        show_moment(body, "throw_ring", self.age)
        self.minos.acting = {"throw_ring": _part(min(self.age, OVER_AT - self.age), 0, MIXES_IN)}
        self._turn()
        if self.age >= LETS_FINGER_GO:
            self._move_ring()
        if self.age >= OVER_AT and not self.ring:
            self.stop()
            self.is_gone = True

    def _turn(self) -> None:
        x, y = self.minos.unit.position
        window = atan2(THROUGH.x - x - 0.5, -THROUGH.z - y - 0.5)
        turn = (window - self._looked + pi) % (2 * pi) - pi  # the shorter way
        angle = self._looked + turn * (_part(self.age, *TURNS) - _part(self.age, *TURNS_BACK))
        self.minos.unit.looks_toward = sin(angle), cos(angle)

    def _between_fingers(self, side: str) -> Vec3:
        """Between the first finger and the thumb."""
        tips = [scene.getRelativePoint(node, (0, 0, 0)) for name, node in self._joints.items() if name.startswith(side)]
        return Vec3(*(tips[0] + tips[1]) / 2)

    def _move_ring(self) -> None:
        flies_for = self.age - LETS_GO_AT
        if flies_for > FLIES_FOR + FALLS_FOR:
            if self.ring:
                destroy_all(self.ring)
                self.ring = None
            return
        if not self.ring:
            self.ring, self.is_gone = make_seal_ring(scene), True
        if flies_for < 0:
            self._hold_ring(self.age)
            return
        before = flies_for - time.dt
        way, was_at = THROUGH - self._start, Vec3(*self.ring.position)
        up = way.y / FLIES_FOR + GRAVITY * FLIES_FOR / 2
        self.ring.position = self._start + Vec3(
            way.x * flies_for / FLIES_FOR, up * flies_for - GRAVITY * flies_for ** 2 / 2, way.z * flies_for / FLIES_FOR,
        )
        self.ring.rotation = Vec3(1100 * flies_for, 300 * flies_for, 0)
        self.ring.setScale(IN_HAND + (IN_FLIGHT - IN_HAND) * min(flies_for / 0.15, 1))
        if self.age >= self._next_glint and flies_for < FLIES_FOR:
            self._next_glint = self.age + GLINTS_EVERY
            Flying(GLINT, was_at + (self.ring.position - was_at) * random.random())
        if before < FLIES_FOR <= flies_for:
            sounds.play("wade", loudness=0.16, pitch=1.35, after=SPLASH_AFTER)  # far below

    def _hold_ring(self, moment: float) -> None:
        """In the fingers of the hand that has it at this moment."""
        left, right = self._between_fingers("Left"), self._between_fingers("Right")
        part = _part(moment, IN_OTHER_HAND - 0.12, IN_OTHER_HAND + 0.12)
        self._start = left + (right - left) * part
        self.ring.position = self._start
        self.ring.setScale(1 + (IN_HAND - 1) * part)
        self.ring.rotation = Vec3(60, self.minos.rotation_y, 0)

    def stop(self) -> None:
        """Also when something interrupts it. Then the ring is on his finger again."""
        if self.ring:
            destroy_all(self.ring)
            self.ring = None
        if self.age is not None:
            self.minos.acting = {"throw_ring": 0.0}
            for name, node in self._joints.items():
                let_go(self.minos.body, name, node)
        self.age, self.is_gone, self._joints = None, False, {}

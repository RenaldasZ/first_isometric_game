import random
from collections.abc import Iterable
from math import asin, cos, degrees, hypot, radians, sin

from ursina import Entity, Vec3, clamp, time

from client.core.unit import Unit
from client.world.boulder import make_boulder, make_pebbles
from client.world.character import GIFT_PLACE, STONE_FALLS, STONE_GOES, STONE_RISES, STRAINS_UNTIL, Character
from client.world.effects import DUST, STEP_DUST, STONES, CameraShake, Flying
from client.world.gift_light import GiftLight
from client.world.shaders import loose_stone_shader, stone_shader
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.quests import HEAVE_TIME, LIFT_TIME, can_reach_stone
from shared.units import distance
from shared.world import HEAVE_TILE, STONE

TREMBLES = 0.006  # tiles
DUST_EVERY = 0.45  # seconds
GIVES_UP_TIME = 3.0  # seconds after an attempt in which the screen says that the stone is too heavy
PIVOT = 0.85  # tiles behind the middle: the edge on which it turns
OPEN = 56  # degrees; so it stands while the gift comes out
OPENS_IN = 0.7  # seconds from the last push until it stands so
FALL_SPEED = 420  # degrees per second, every second faster
SHAKE_FELT = 14.0  # tiles


class HeavyStone(Entity):
    """The stone in the west of the island. Whoever is strong enough turns it over and finds a gift.

    Then it falls back into its place, because everyone has to lift it for themselves.
    """

    HEIGHT = 1.5
    HALF_WIDTH = 1.3

    def __init__(self, shake: CameraShake) -> None:
        x, y, width, height = STONE
        self.place = Vec3(x + width / 2, 0, -(y + height / 2))
        self.pivot = self.place + Vec3(0, 0, PIVOT)
        super().__init__(position=self.pivot)
        self.boulder = Entity(parent=self, model=make_boulder(), shader=loose_stone_shader, z=-PIVOT)
        self.boulder.setShaderInput("home", self.place)
        Entity(position=self.place, model=make_pebbles(), shader=stone_shader)
        self.light = GiftLight(to_3d(*HEAVE_TILE) + Vec3(GIFT_PLACE.x, 0, GIFT_PLACE.z), self.place)
        self.shake = shake
        self.is_awaited = False  # the player clicked it and is on the way
        self.tried_at: float | None = None  # when the local player began to lift it in vain
        self.lifted_at: float | None = None  # and when really
        self._next_dust = 0.0
        self._grip: Vec3 | None = None  # where the hands took it, seen from the pivot
        self._tilt = 0.0  # degrees
        self._let_go: tuple[float, float] = (0.0, 0.0)  # tilt and shift at the last push
        self._shift = 0.0  # tiles toward the player
        self._falling = 0.0  # degrees per second
        self._light = 0.0

    def refresh(self, characters: Iterable[Character], viewer: tuple[float, float]) -> None:
        """viewer: the place on the map that the camera looks at."""
        characters = list(characters)
        self._tremble(max((c.strain for c in characters), default=0.0))
        lifter = max((c for c in characters if c.is_lifting), key=lambda c: c.lift_time, default=None)
        if lifter and STONE_RISES <= lifter.lift_time < STONE_FALLS:
            self._falling = 0.0
            self._follow(lifter)
        elif self._tilt > 0:
            self._fall(viewer)
        else:
            self._grip = None
        self.rotation_x = self._tilt
        shines = self._tilt > 15 and not self._falling
        self._light += clamp((1.0 if shines else 0.0) - self._light, -time.dt * 3, time.dt * 1.5)
        self.light.show(self._tilt / OPEN, self._light)

    def _tremble(self, strength: float) -> None:
        now = time.monotonic()
        self.position = self.pivot + Vec3(sin(now * 71), 0, sin(now * 53)) * TREMBLES * strength
        self.position -= Vec3(0, 0, self._shift)
        if strength > 0.5 and now >= self._next_dust:
            self._next_dust = now + DUST_EVERY
            Flying(STEP_DUST, self.place + Vec3(random.uniform(-1.1, 1.1), 0.05, random.uniform(-1.0, -0.8)))

    def _follow(self, lifter: Character) -> None:
        """At first its edge is where the hands are. After the last push it turns farther by itself."""
        if lifter.lift_time < STONE_GOES:
            hands = lifter.between_hands - self.pivot
            if not self._grip:
                self._grip = hands
            far = hypot(self._grip.y, self._grip.z)
            start = asin(self._grip.y / far)
            angle = asin(clamp(hands.y / far, -1, 1))
            self._tilt = max(degrees(angle - start), 0.0)
            self._shift = -(hands.z + far * cos(angle))
            self._let_go = (self._tilt, self._shift)
            return
        part = clamp((lifter.lift_time - STONE_GOES) / OPENS_IN, 0, 1)
        part = 1 - (1 - part) ** 2
        tilt, shift = self._let_go
        self._tilt = tilt + (OPEN - tilt) * part
        self._shift = shift * (1 - part)

    def _fall(self, viewer: tuple[float, float]) -> None:
        self._falling += FALL_SPEED * time.dt * max(cos(radians(self._tilt)), 0.4)
        self._tilt -= self._falling * time.dt
        self._shift *= max(1 - 8 * time.dt, 0)
        if self._tilt > 0:
            return
        self._tilt = self._shift = self._falling = 0.0
        front = self.place - Vec3(0, 0, 0.95)
        Flying(DUST, front + Vec3(0, 0.12, 0))
        Flying(STONES, front + Vec3(0, 0.05, 0))
        sounds.play("boom", self.place)
        away = distance(viewer, (self.place.x, -self.place.z))
        self.shake.add(0.28 * clamp(1 - away / SHAKE_FELT, 0, 1))

    @property
    def is_being_lifted(self) -> bool:
        """By the local player."""
        now = time.monotonic()
        return (self.tried_at is not None and now < self.tried_at + HEAVE_TIME) or (
            self.lifted_at is not None and now < self.lifted_at + LIFT_TIME
        )

    @property
    def was_too_heavy(self) -> bool:
        """The local player has just given up."""
        return self.tried_at is not None and 0 <= time.monotonic() - self.tried_at - STRAINS_UNTIL < GIVES_UP_TIME

    def is_ready_to_lift(self, player: Unit) -> bool:
        return self.is_awaited and can_reach_stone(player.tile) and not player.is_moving

    @staticmethod
    def is_near(player: Unit) -> bool:
        return distance(player.tile, HEAVE_TILE) < 2

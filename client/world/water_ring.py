"""The wave that a player calls: water rises around them, breaks to all sides and runs away over the ground."""
import random
from functools import cache
from math import cos, pi, sin

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, clamp, destroy, time

from client.world.effects import SPLASH, SPRAY, Flying
from client.world.light import SUN_VIEW
from client.world.shaders import wet_ground_shader, water_ring_shader
from client.world.shapes import ring, slope_at
from shared.skills import WAVE

RISES_AT, BREAKS_AT = 0.22, WAVE.hits_at[0] - 0.2  # seconds after the player has begun to move
RUNS_FOR = 0.9  # seconds, over the ground
DRIES_IN = 2.6
STARTS_FROM, ENDS_AT = 1.05, WAVE.reach + 0.4  # tiles from the player
RISES_TO, HIGHEST = 0.62, 1.15  # tiles
SPRAYS = 9  # places around the player where drops fly
SPRAY_EVERY, SPRAYS_UNTIL = 0.05, 0.6  # seconds: somewhere on its top while it runs
AROUND, ACROSS = 144, 28  # how many pieces the shape has


@cache
def _shape() -> Mesh:
    """A flat ring. The graphics card bends it into a wave: x and z say where around, y how far across."""
    vertices, triangles = [], []
    for i in range(AROUND + 1):
        angle = 2 * pi * i / AROUND
        vertices += [Vec3(cos(angle), j / ACROSS, sin(angle)) for j in range(ACROSS + 1)]
    row = ACROSS + 1
    for i in range(AROUND):
        for j in range(ACROSS):
            a = i * row + j
            triangles += [a, a + row, a + 1, a + 1, a + row, a + row + 1]
    return Mesh(vertices=vertices, normals=[Vec3(0, 1, 0)] * len(vertices), triangles=triangles)


def wave_at(age: float) -> tuple[float, float, float]:
    """How far from the player its front is, how high it is, and how much of it is left from 1 to 0."""
    if age < BREAKS_AT:
        risen = _gently((age - RISES_AT) / (BREAKS_AT - RISES_AT))
        return STARTS_FROM - 0.25 * risen, RISES_TO * risen, 1.0
    part = clamp((age - BREAKS_AT) / RUNS_FOR, 0, 1)
    start = STARTS_FROM - 0.25
    height = RISES_TO + (HIGHEST - RISES_TO) * _gently(part / 0.22)
    return start + (ENDS_AT - start) * (1 - (1 - part) ** 2.2), height * (1 - _gently((part - 0.22) / 0.78)), 1 - _gently((part - 0.6) / 0.4)


def _gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)


class WaterRing(Entity):
    """Removes itself."""

    def __init__(self, place: Vec3, age: float = 0.0) -> None:
        """age: seconds since the player began to move."""
        super().__init__(position=place, rotation_x=-slope_at(place.x, -place.z))
        self.age = age
        self.has_broken = False
        self.next_spray = BREAKS_AT
        self.water = Entity(parent=self, shader=water_ring_shader, double_sided=True)
        _shape().instanceTo(self.water)
        self.wet = Entity(parent=self, model=ring(0.0, 1.0), scale=ENDS_AT, y=0.035, shader=wet_ground_shader, double_sided=True)
        for part, order in ((self.wet, 4), (self.water, 5)):
            part.setTransparency(TransparencyAttrib.MAlpha)
            part.setBin("fixed", order)
            part.hide(SUN_VIEW)
        self.wet.setDepthWrite(False)
        self.water.node().setBounds(OmniBoundingVolume())  # Panda does not know the real shape
        self.water.node().setFinal(True)
        self._show()

    def _show(self) -> None:
        front, height, left = wave_at(self.age)
        is_seen = self.age > RISES_AT and left > 0
        if self.water.enabled != is_seen:
            self.water.enabled = is_seen
        self.water.setShaderInput("ring", Vec3(front, max(height, 0.001), left))
        dry = clamp((self.age - BREAKS_AT - RUNS_FOR * 0.6) / DRIES_IN, 0, 1)
        wet_to = front if self.age > RISES_AT else 0.0
        self.wet.setShaderInput("wet", Vec3(wet_to / ENDS_AT, 1 - dry, ENDS_AT))

    def update(self) -> None:
        self.age += time.dt
        if not self.has_broken and self.age >= BREAKS_AT:
            self.has_broken = True
            for i in range(SPRAYS):
                angle = 2 * pi * i / SPRAYS
                Flying(SPRAY, self.position + Vec3(cos(angle) * 1.1, 0.5, sin(angle) * 1.1))
        if self.next_spray <= self.age < BREAKS_AT + SPRAYS_UNTIL:
            self.next_spray = self.age + SPRAY_EVERY
            front, height, _ = wave_at(self.age)
            angle = random.uniform(0, 2 * pi)
            Flying(SPLASH, self.position + Vec3(cos(angle) * front, height * 0.8, sin(angle) * front))
        if self.age > BREAKS_AT + RUNS_FOR + DRIES_IN:
            destroy(self)
            return
        self._show()

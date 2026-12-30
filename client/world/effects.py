"""Short-lived things: dust, drops, sparks, rings of a roar and a shaking camera."""
import random
from dataclasses import dataclass
from functools import cache
from math import atan2, cos, degrees, exp, hypot, pi, sin

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera, color, destroy, time

from client.world.light import SUN_VIEW
from client.world.shaders import burst_shader
from client.world.shapes import ring


@dataclass(frozen=True)
class Burst:
    """Many small pieces that fly out of one place."""

    count: int
    color: tuple[float, float, float, float]
    size: float  # tiles
    outward: tuple[float, float]  # slowest and fastest, tiles per second
    upward: tuple[float, float]
    gravity: float
    life: float  # seconds
    grows: float = 0.0  # how many times bigger a piece gets in a second
    drag: float = 0.0  # how quickly the air stops it
    glows: bool = False  # is as bright at night as in the day


DUST = Burst(80, (0.70, 0.60, 0.44, 0.42), 0.34, (2.0, 7.5), (0.2, 2.2), 0.8, 1.3, grows=1.6, drag=2.2)
STONES = Burst(40, (0.36, 0.29, 0.20, 1), 0.05, (0.8, 3.6), (3.0, 7.0), 14, 1.0)
STEP_DUST = Burst(14, (0.70, 0.60, 0.44, 0.30), 0.18, (0.3, 1.2), (0.1, 0.6), 0.4, 0.8, grows=1.5, drag=1.5)
DRY_DIRT = Burst(16, (0.30, 0.23, 0.15, 1), 0.030, (0.5, 1.8), (0.8, 2.4), 9, 0.6)
STRAW = Burst(26, (0.86, 0.70, 0.36, 1), 0.022, (0.4, 2.0), (0.4, 2.4), 6, 0.8, drag=1.5)
DUST_OF_BLOW = Burst(46, (0.70, 0.60, 0.44, 0.36), 0.22, (1.0, 4.2), (0.2, 1.6), 0.8, 1.0, grows=1.5, drag=2.4)
SPLASH = Burst(90, (0.88, 0.96, 1.0, 0.75), 0.035, (0.4, 1.9), (1.6, 4.4), 9, 0.9)
GLINT = Burst(5, (1.0, 0.82, 0.38, 0.9), 0.022, (0.05, 0.40), (-0.15, 0.35), 0.7, 0.6, drag=2.0, glows=True)  # behind gold that flies
GLORY = Burst(70, (1.0, 0.80, 0.30, 0.9), 0.030, (0.15, 0.7), (1.0, 3.2), 0.6, 1.5, drag=0.8, glows=True)
SPRAY = Burst(60, (0.88, 0.96, 1.0, 0.45), 0.075, (0.5, 2.6), (1.5, 5.5), 8, 1.1)  # in front of the big wave
STEAM = Burst(16, (0.80, 0.85, 0.92, 0.10), 0.16, (0.2, 0.9), (0.8, 3.0), -0.3, 1.5, grows=1.8, drag=1.0)
FIRE_SPARKS = Burst(110, (1.0, 0.56, 0.16, 1), 0.040, (0.8, 5.0), (2.0, 7.5), 6, 1.6, drag=0.6, glows=True)  # the fire in the cave, struck by a club
ASH = Burst(34, (0.34, 0.22, 0.15, 0.16), 0.40, (0.5, 3.6), (0.8, 4.2), 0.2, 2.6, grows=1.2, drag=1.5, glows=True)
SPARKS = Burst(22, (1.0, 0.84, 0.45, 1), 0.032, (1.0, 3.4), (0.4, 3.0), 7, 0.45, glows=True)


@cache
def _pieces(burst: Burst) -> Mesh:
    """Every piece is a small square. The graphics card moves it, see burst_shader."""
    rng = random.Random(burst.count)
    vertices, ways, uvs, triangles = [], [], [], []
    for i in range(burst.count):
        angle, speed = rng.uniform(0, 2 * pi), rng.uniform(*burst.outward)
        way = Vec3(cos(angle) * speed, rng.uniform(*burst.upward), sin(angle) * speed)
        size = burst.size * rng.uniform(0.6, 1.4)
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(x * size, y * size, 0))
            ways.append(way)
            uvs.append((x, y))
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    return Mesh(vertices=vertices, normals=ways, uvs=uvs, triangles=triangles)


class Flying(Entity):
    """One burst in the world. Removes itself."""

    def __init__(self, burst: Burst, place: Vec3) -> None:
        super().__init__(position=place, shader=burst_shader, double_sided=True)
        _pieces(burst).instanceTo(self)
        self.burst = burst
        self.age = 0.0
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.setShaderInput("piece_color", burst.color)
        self.setShaderInput("glows", float(burst.glows))
        self.setShaderInput("flight", (burst.gravity, burst.life, burst.grows, burst.drag))
        self.setShaderInput("to_right", camera.right)
        self.setShaderInput("to_up", camera.up)
        self.setShaderInput("age", 0.0)
        self.node().setBounds(OmniBoundingVolume())  # the pieces fly out of the shape that Panda knows
        self.node().setFinal(True)

    def update(self) -> None:
        self.age += time.dt
        self.setShaderInput("age", self.age)
        if self.age > self.burst.life:
            destroy(self)


class Wave(Entity):
    """A ring that quickly grows and fades: on the ground after a blow, in the air from a roar."""

    def __init__(self, place: Vec3, size: float, life: float, tint, strength: float, in_air: bool = False,
                 delay: float = 0.0) -> None:
        super().__init__(position=place, model=ring(0.86, 1.0), double_sided=True, color=tint, scale=0.01)
        if in_air:
            self.rotation = (camera.rotation_x - 90, camera.rotation_y, 0)  # faces the camera
            self.setDepthTest(False)  # the ground must not cut it
        self.size, self.life, self.strength = size, life, strength
        self.age = -delay
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.alpha = 0

    def update(self) -> None:
        self.age += time.dt
        part = self.age / self.life
        if part >= 1:
            destroy(self)
        elif part > 0:
            self.scale = self.size * (1 - (1 - part) ** 2)
            self.alpha = self.strength * (1 - part)


RED, GOLD = (1, 0.16, 0.06), (1, 0.74, 0.22)


def _danger_sign(parent: Entity, model, strength: float, paint: tuple[float, float, float] = RED) -> Entity:
    """Something red on the ground."""
    part = Entity(parent=parent, model=model, color=color.rgba(*paint, strength), double_sided=True)
    part.setTransparency(TransparencyAttrib.MAlpha)
    part.setDepthWrite(False)
    part.setDepthTest(False)  # grass must not hide it
    part.setBin("fixed", 4)
    part.hide(SUN_VIEW)
    return part


class DangerCircle(Entity):
    """Shows where a blow to the ground will hurt. The inside fills up until the blow lands."""

    def __init__(self, radius: float, half_angle: float = 180) -> None:
        """half_angle: a smaller one makes only a part of the circle, around its forward direction."""
        super().__init__(enabled=False)
        self.radius = radius
        self.edge = self._part(ring(0.965, 1.0, half_angle=half_angle), 0.9)
        self.edge.scale = radius
        self.inside = self._part(ring(0.0, 1.0, half_angle=half_angle), 0.34)

    def _part(self, model: Mesh, strength: float) -> Entity:
        return _danger_sign(self, model, strength)

    def show(self, place: Vec3, part: float) -> None:
        """part: 0 when the blow starts, 1 when it lands."""
        self.enabled = True
        self.position = place + Vec3(0, 0.03, 0)
        self.inside.scale = max(self.radius * part, 0.01)


class DangerLine(Entity):
    """Shows where a boar will run. It fills up until the boar starts, and gets shorter while it runs."""

    EDGE = 0.05  # tiles
    NEARER = 0.4  # tiles toward the camera: grass does not cover it, and on the screen it stays in the same place

    def __init__(self, half_width: float, paint: tuple[float, float, float] = RED) -> None:
        """paint: golden for the bull, because there one has to stay on the line."""
        super().__init__(enabled=False)
        self.half_width = half_width
        self.inside = _danger_sign(self, "quad", 0.34, paint)
        self.edges = [_danger_sign(self, "quad", 0.85, paint) for _ in range(3)]
        for part in (self.inside, *self.edges):
            part.rotation_x = 90
            part.setDepthTest(True)  # the boar and people cover it

    def show(self, start: Vec3, end: Vec3, part: float, skip: float) -> None:
        """part: 0 when it appears, 1 when the boar starts. skip: tiles at the start that the boar itself covers."""
        way = end - start
        whole = hypot(way.x, way.z)
        length = whole - skip
        self.enabled = length > 0
        if not self.enabled:
            return
        self.position = start + way * (skip / whole) - camera.forward * self.NEARER
        self.rotation_y = degrees(atan2(way.x, way.z))
        self.inside.position, self.inside.scale = (0, 0, length * part / 2), (self.half_width * 2, length * part, 1)
        left, right, far = self.edges
        left.position, right.position = (-self.half_width, 0, length / 2), (self.half_width, 0, length / 2)
        left.scale = right.scale = (self.EDGE, length, 1)
        far.position, far.scale = (0, 0, length), (self.half_width * 2 + self.EDGE, self.EDGE, 1)

    def hide_line(self) -> None:
        if self.enabled:
            self.enabled = False


class CameraShake:
    def __init__(self) -> None:
        self.strength = 0.0  # tiles

    def add(self, strength: float) -> None:
        self.strength = max(self.strength, strength)

    def apply(self) -> None:
        """Move the camera a little. Call after it was put in its place."""
        if self.strength < 0.002:
            return
        t = time.monotonic()
        camera.position += (camera.right * sin(t * 61) + camera.up * sin(t * 47 + 1)) * self.strength
        self.strength *= exp(-5 * time.dt)

"""The basket in which the sea brings a child to the island."""
from math import cos, pi, sin

from ursina import Entity, Vec3, time

from client.world.cleanup import set_enabled
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_sheet
from client.world.shaders import plain_shader, wood_shader
from client.world.shapes import ball, lit_shape
from client.world.vegetables import weave

RADIUS, HEIGHT, LONGER = 0.26, 0.20, 1.5
WOOL: RgbColor = (0.80, 0.74, 0.62)
WOOL_EDGE: RgbColor = (0.36, 0.45, 0.55)
SKIN = "#f2c3a6"
HEAD = Vec3(0, 0.215, 0.185)  # the head of the child lies at the +z end
HEAD_SIZE = 0.17

FISTS_AT = 0.228  # height


class Cradle(Entity):
    """Its bottom is at height 0 and it is longer along z."""

    def __init__(self) -> None:
        super().__init__()
        mesh = MeshBuilder()
        weave(mesh, RADIUS, HEIGHT, LONGER)
        basket = Entity(parent=self, model=mesh.build(), shader=wood_shader, double_sided=True)
        basket.set_shader_input("grain_size", 0.25)
        self._add_cloth(self, _bed, 24)
        self.child = Entity(parent=self)
        self._add_cloth(self.child, _wrapped, 28)
        self._add_head()
        self.fists = [
            _round_shape(self.child, SKIN, (side * 0.040, FISTS_AT, 0.045), (0.036, 0.032, 0.040)) for side in (-1, 1)
        ]
        self.blanket = Entity(parent=self)  # over the face, until somebody moves it
        self._add_cloth(self.blanket, _cover, 20)
        self.uncover(0)

    def _add_head(self) -> None:
        head = Entity(parent=self.child, position=HEAD, rotation_x=-40)  # on something soft
        _round_shape(head, SKIN, (0, 0, 0), (HEAD_SIZE * 0.92, HEAD_SIZE * 0.92, HEAD_SIZE))
        # The face looks up: +y is in front of it, and +z is the top of the head.
        front = HEAD_SIZE * 0.46
        for side in (-1, 1):
            _round_shape(head, "#5a3324", (side * 0.029, front * 0.90, 0.006), (0.030, 0.007, 0.006))  # closed eyes
            _round_shape(head, "#f3bca2", (side * 0.036, front * 0.70, -0.020), (0.056, 0.032, 0.054))  # cheeks
        _round_shape(head, SKIN, (0, front * 1.02, -0.012), (0.018, 0.020, 0.018))
        _round_shape(head, "#b8604f", (0, front * 0.93, -0.037), (0.022, 0.012, 0.009))
        hood = MeshBuilder()
        add_sheet(hood, _hood, 20, 10, Vec3(0, 0, 1), lambda u, v: WOOL_EDGE if v < 0.12 else WOOL)
        Entity(parent=head, model=hood.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0)

    @staticmethod
    def _add_cloth(parent: Entity, point, detail: int) -> None:
        mesh = MeshBuilder()
        add_sheet(mesh, point, detail, detail, Vec3(0, 1, 0), lambda u, v: _wool_tint(u, v))
        Entity(parent=parent, model=mesh.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0)

    def uncover(self, part: float) -> None:
        """Move the blanket from the face: 0 = covered, 1 = it hangs over the edge."""
        self.blanket.position = Vec3(-0.19 * part, 0.05 * sin(pi * part) - 0.03 * part, -0.10 * part)
        self.blanket.rotation_z = 34 * part
        for fist in self.fists:
            set_enabled(fist, part > 0.3)  # before that they would come through the blanket

    def stir(self, amount: float) -> None:
        """The child moves a little. amount: 0 = sleeps."""
        now = time.monotonic()
        self.child.rotation_z = 3.5 * amount * sin(now * 2.6)
        for i, fist in enumerate(self.fists):
            fist.y = FISTS_AT + amount * 0.030 * max(sin(now * 3.1 + 2 * i), 0)
            fist.z = 0.045 + amount * 0.020 * sin(now * 2.3 + i)


def _round_shape(parent: Entity, tint: str, place: tuple, size: tuple) -> Entity:
    shape = lit_shape(parent, ball(20), tint, place, size)
    shape.double_sided = True  # otherwise only the far side of a ball is drawn, and light from the front misses it
    return shape


def _wool_tint(u: float, v: float) -> RgbColor:
    is_edge = min(u, 1 - u, v, 1 - v) < 0.05
    shade = 0.93 + 0.07 * sin(u * 31 + 2 * sin(v * 9))
    return tuple(part * shade for part in (WOOL_EDGE if is_edge else WOOL))


def _bed(u: float, v: float) -> Vec3:
    """What the child lies on: it goes up at the sides of the basket."""
    x, z = 2 * u - 1, 2 * v - 1
    x, z = x * (1 - z * z / 2) ** 0.5, z * (1 - x * x / 2) ** 0.5  # a square becomes round
    away = x * x + z * z
    r = RADIUS * 0.88
    return Vec3(x * r, 0.06 + 0.12 * away ** 2 + 0.008 * sin(u * 25) * sin(v * 19), z * r * LONGER)


def _wrapped(u: float, v: float) -> Vec3:
    """The body in its cloth, from the feet (v = 0) to the neck. The cloth goes around it at a slant."""
    around = pi * (1.15 * u - 0.075)
    wide = 0.115 * sin(pi * min(0.10 + 0.72 * v, 0.62)) ** 0.7
    fold = 0.006 * sin(9 * v + 3 * u * pi)
    if v < 0.02:
        wide = 0.01
    return Vec3(-cos(around) * (wide + fold), 0.10 + sin(around) * (wide * 0.95 + fold), -0.27 + 0.42 * v)


def _hood(u: float, v: float) -> Vec3:
    """Around the head, open in front of the face."""
    around, back = 2 * pi * u, pi * (0.33 + 0.67 * v)
    r = HEAD_SIZE * 0.55
    return Vec3(sin(back) * cos(around) * r, cos(back) * r, sin(back) * sin(around) * r * 1.05)


def _cover(u: float, v: float) -> Vec3:
    x, z = 2 * u - 1, v
    return Vec3(x * 0.17, 0.315 - 0.10 * x * x - 0.05 * (2 * z - 1) ** 2 + 0.006 * sin(z * 21 + x * 5), 0.34 * z - 0.02)

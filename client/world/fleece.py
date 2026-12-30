"""The skin of a sheep from Polyphemus: tied into a roll, and later the sail of the boat."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_sheet, add_stick
from client.world.shaders import plain_shader, wood_shader
from client.world.terrain import smooth_noise

WOOL: RgbColor = (0.86, 0.80, 0.68)
LEATHER: RgbColor = (0.70, 0.55, 0.40)
ROPE: RgbColor = (0.52, 0.42, 0.28)
WOOD: RgbColor = (0.62, 0.50, 0.37)

ROLL_LENGTH, ROLL_THICK = 0.46, 0.095  # half of its thickness; tiles
CURL = 0.022  # how far a lock of wool stands out

MAST_HEIGHT, SAIL_WIDTH, SAIL_HEIGHT = 2.75, 1.75, 1.65
SAIL_TOP = 2.55
BULGE = 0.42  # how far the wind pushes the middle


def _curls(x: float, y: float) -> float:
    """From 0 to 1: how high the wool is here."""
    return 0.62 * smooth_noise(x, y, 5) + 0.38 * smooth_noise(x * 2.3, y * 2.3, 9)


def _woolly(height: float, x: float, y: float) -> RgbColor:
    """Deep between the locks it is darker, and here and there a little yellow."""
    light = 0.50 + 0.62 * height
    yellow = 0.12 * smooth_noise(x * 0.3, y * 0.3, 3)
    return WOOL[0] * light, WOOL[1] * light * (1 - yellow * 0.6), WOOL[2] * light * (1 - yellow * 2)


def make_roll(parent: Entity) -> Entity:
    """Along x, its middle in the middle."""
    mesh = MeshBuilder()

    def height(u: float, v: float) -> float:
        around = v * 2 * pi  # the same at v = 0 and v = 1
        return _curls(u * 13 + 2 * cos(around), 5 + 3.2 * sin(around) + 3.2 * cos(around))

    def point(u: float, v: float) -> Vec3:
        tied = max(1 - abs(abs(u - 0.5) - 0.27) / 0.07, 0)  # two ropes squeeze it
        end = max(1 - min(u, 1 - u) / 0.05, 0)
        radius = (ROLL_THICK + CURL * height(u, v)) * (1 - 0.20 * tied) * (1 - 0.18 * end * end)
        angle = 2 * pi * v
        return Vec3((u - 0.5) * ROLL_LENGTH, cos(angle) * radius, sin(angle) * radius)

    add_sheet(mesh, point, 60, 48, Vec3(0, 1, 0), lambda u, v: _woolly(height(u, v), u * 13, v * 8))
    for i in range(len(mesh.vertices)):  # the outer side is away from the middle all around
        place, normal = mesh.vertices[i], mesh.normals[i]
        if normal.y * place.y + normal.z * place.z < 0:
            mesh.normals[i] = -normal
    for side in (-1, 1):  # the ends show how it is rolled
        middle = Vec3(side * ROLL_LENGTH / 2, 0, 0)
        for turn in range(3):
            radius = ROLL_THICK * (0.88 - 0.28 * turn)
            shade = (0.95, 0.60, 0.85)[turn]
            add_stick(mesh, [middle - Vec3(side * 0.02, 0, 0), middle + Vec3(side * (0.002 + 0.003 * turn), 0, 0)], [radius, radius],
                      tuple(part * shade for part in LEATHER), 18)
    for at in (-0.27, 0.27):
        ring = [
            Vec3(at * ROLL_LENGTH, cos(a) * (ROLL_THICK + 0.006), sin(a) * (ROLL_THICK + 0.006))
            for a in (2 * pi * i / 16 for i in range(17))
        ]
        for a, b in zip(ring, ring[1:]):
            add_stick(mesh, [a, b], [0.011, 0.011], ROPE, 5)
    roll = Entity(parent=parent, model=mesh.build(), shader=plain_shader, double_sided=True)
    roll.set_shader_input("shine", 0.0)
    return roll


def _edge(v: float) -> float:
    """Half of the width of a sheepskin, from the neck (0) to the tail (1): the legs stick out."""
    legs = max(1 - abs(v - 0.16) / 0.13, 0) ** 0.7 * 0.24 + max(1 - abs(v - 0.86) / 0.12, 0) ** 0.7 * 0.26
    return min(0.72 + legs + 0.05 * smooth_noise(v * 9, 1, 4), 1.0)


def _hangs(u: float, v: float, lift: float) -> Vec3:
    """A place on the sail. The wind blows toward z."""
    aside = (u * 2 - 1) * _edge(v)
    push = BULGE * sin(pi * min(v * 0.62 + 0.06, 1)) * (1 - 0.55 * aside * aside)
    ragged = 0.05 * smooth_noise(u * 7, 3, 6) * v
    return Vec3(aside * SAIL_WIDTH / 2, SAIL_TOP - v * SAIL_HEIGHT * (1 - 0.06 * aside * aside) + ragged, 0.09 + push + lift)


class Sail(Entity):
    """A mast with the skin on it. Its foot stands at (0, 0, 0), and z is where the boat goes."""

    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent)
        rng, wood = random.Random(2), MeshBuilder()
        add_stick(wood, [Vec3(0, 0, 0), Vec3(0.01, MAST_HEIGHT * 0.5, 0), Vec3(0, MAST_HEIGHT, 0)], [0.050, 0.044, 0.030], WOOD, 9)
        yard = SAIL_WIDTH / 2 + 0.12
        add_stick(wood, [Vec3(-yard, SAIL_TOP + 0.03, 0.06), Vec3(0, SAIL_TOP + 0.06, 0.06), Vec3(yard, SAIL_TOP + 0.03, 0.06)], [0.022, 0.032, 0.022], WOOD, 8)
        pole = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True)
        pole.set_shader_input("grain_size", 0.8)

        skin = MeshBuilder()

        def wool(u: float, v: float) -> float:
            return _curls(u * 26, v * 25)

        # The wool looks ahead, and the smooth side of the leather catches the wind.
        add_sheet(skin, lambda u, v: _hangs(u, v, 0.03 + 0.045 * wool(u, v)), 84, 80, Vec3(0, 0, 1), lambda u, v: _woolly(wool(u, v), u * 26, v * 25))
        add_sheet(skin, lambda u, v: _hangs(u, v, 0.0), 28, 26, Vec3(0, 0, -1),
                  lambda u, v: tuple(part * (0.78 + 0.34 * smooth_noise(u * 6, v * 6, 8)) for part in LEATHER))
        for i in range(9):  # tied to the yard
            x = (i / 8 * 2 - 1) * SAIL_WIDTH / 2 * 0.80
            add_stick(skin, [Vec3(x, SAIL_TOP + 0.09, 0.03), Vec3(x + rng.uniform(-0.02, 0.02), SAIL_TOP - 0.05, 0.13)], [0.012, 0.012], ROPE, 5)
        for side in (-1, 1):  # ropes from the lower corners to the tail of the boat, and from the top to its sides
            corner = _hangs(0.5 + side * 0.5, 0.86, 0.02)
            add_stick(skin, [corner, Vec3(side * 0.42, 0.42, -1.15)], [0.010, 0.010], ROPE, 5)
            add_stick(skin, [Vec3(0, MAST_HEIGHT - 0.10, 0), Vec3(side * 0.58, 0.45, -0.25)], [0.009, 0.009], ROPE, 5)
        self.skin = Entity(parent=self, model=skin.build(), shader=plain_shader, double_sided=True)
        self.skin.set_shader_input("shine", 0.0)

    def blow(self, seconds: float) -> None:
        """The wind is never even."""
        self.skin.scale_z = 1 + 0.10 * sin(seconds * 1.7) + 0.05 * sin(seconds * 4.3)

"""What grows and lies on the bottom of the Mediterranean Sea: red coral, sea fans, sponges, sea grass, shells, urchins and starfish.

There are no reefs of round tropical corals there.
"""
import random
from math import cos, pi, sin

from ursina import Vec3, color

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_sheet, add_stick
from client.world.plants import random_vector
from client.world.shapes import lathe

CORAL_RED: RgbColor = (0.86, 0.13, 0.10)
FAN_COLORS: tuple[RgbColor, ...] = ((0.62, 0.16, 0.42), (0.92, 0.62, 0.16), (0.78, 0.24, 0.30))
SPONGE_COLORS: tuple[RgbColor, ...] = ((0.93, 0.66, 0.20), (0.90, 0.42, 0.16), (0.62, 0.42, 0.66))
UP = Vec3(0, 1, 0)


def add_red_coral(mesh: MeshBuilder, rng: random.Random, root: Vec3, height: float, away: Vec3 = UP) -> None:
    """A small tree without leaves. away: from the rock on which it grows."""
    def grow(start: Vec3, way: Vec3, length: float, thick: float, level: int) -> None:
        bend = (way + random_vector(rng) * 0.22).normalized()
        middle, end = start + way * length * 0.5, start + (way + bend) * length * 0.5
        add_stick(mesh, [start, middle, end], [thick, thick * 0.88, thick * 0.72], CORAL_RED, 6)
        if level == 0:
            return
        for _ in range(rng.choice((2, 2, 3))):
            side = (bend + random_vector(rng) * 0.55 + UP * 0.18).normalized()
            grow(rng.choice((middle, end, end)), side, length * rng.uniform(0.60, 0.85), thick * 0.70, level - 1)

    for _ in range(rng.choice((2, 3))):
        grow(root, (away + UP * 0.5 + random_vector(rng) * 0.35).normalized(), height * 0.36, height * 0.050, 3)


def add_sea_fan(mesh: MeshBuilder, rng: random.Random, root: Vec3, height: float, tint: RgbColor) -> None:
    """It grows flat, across the current, and sways as a whole: alpha says how far."""
    turn = rng.uniform(-0.5, 0.5) + pi / 4  # its wide side is turned to the camera
    side = Vec3(cos(turn), 0, sin(turn))
    front = side.cross(UP).normalized()

    def line(start: Vec3, angle: float, length: float, thick: float, level: int) -> None:
        points, at, steps = [start], start, 4
        for _ in range(steps):
            angle += rng.uniform(-0.13, 0.13) - angle * 0.05
            at = at + (side * sin(angle) + UP * cos(angle)) * length / steps + front * rng.uniform(-0.01, 0.01)
            points.append(at)
        for i, (low, high) in enumerate(zip(points, points[1:])):
            along = (high - low).normalized()
            across = along.cross(front).normalized() * thick * (1 - 0.12 * i)
            corners = [low - across, low + across, high + across * 0.88, high - across * 0.88]
            shades = [color.rgba(*(part * rng.uniform(0.85, 1.1) for part in tint), min(max(c.y - root.y, 0) / 1.6, 0.6)) for c in corners]
            mesh.add(corners, [(front + UP * 0.3).normalized()] * 4, shades, [0, 1, 2, 0, 2, 3])
        if level:
            for i, point in enumerate(points[1:], 1):
                for way in (-1, 1):
                    if level > 1 or rng.random() < 0.8:
                        line(point, angle + way * rng.uniform(0.35, 0.75), length * rng.uniform(0.45, 0.68) * (1.1 - 0.1 * i), thick * 0.66, level - 1)

    line(root, rng.uniform(-0.1, 0.1), height * 0.55, height * 0.019, 3)


def add_sponge(mesh: MeshBuilder, rng: random.Random, root: Vec3, height: float, tint: RgbColor) -> None:
    """A few round tubes with open tops."""
    for _ in range(rng.randint(3, 6)):
        tall, wide = height * rng.uniform(0.5, 1.0), height * rng.uniform(0.11, 0.17)
        outline = [
            (wide * 0.7, -0.1), (wide * 0.85, tall * 0.3), (wide, tall * 0.8), (wide * 1.02, tall * 0.96), (wide * 0.86, tall), (wide * 0.62, tall * 0.95), (wide * 0.5, tall * 0.5),
        ]
        shape, foot = lathe(outline, 12), root + Vec3(rng.uniform(-1, 1), 0, rng.uniform(-1, 1)) * height * 0.24
        lean = Vec3(rng.uniform(-0.2, 0.2), 0, rng.uniform(-0.2, 0.2))
        shades = [color.rgba(*(part * (0.32 if i // 13 == 6 else 0.75 + 0.25 * v.y / tall) for part in tint), 1) for i, v in enumerate(shape.vertices)]
        mesh.add([foot + v + lean * max(v.y, 0) for v in shape.vertices], list(shape.normals), shades, list(shape.triangles))


def add_sea_grass(mesh: MeshBuilder, rng: random.Random, radius: float, ribbons: int) -> None:
    """A round patch of Posidonia, which has its name from Poseidon: long flat ribbons in small bundles. Its middle is at (0, 0)."""
    for _ in range(ribbons // 5):
        angle, away = rng.uniform(0, 2 * pi), radius * rng.random() ** 0.6
        root = Vec3(cos(angle) * away, 0, sin(angle) * away)
        tall = rng.uniform(0.32, 0.62) * (1.15 - 0.5 * away / radius)
        for _ in range(5):
            turn, lean = rng.uniform(0, 2 * pi), rng.uniform(0.05, 0.28)
            side, way = Vec3(cos(turn), 0, sin(turn)) * rng.uniform(0.012, 0.018), Vec3(-sin(turn), 0, cos(turn))
            height, rows = tall * rng.uniform(0.7, 1.1), 5
            old = rng.random() < 0.13  # the oldest ribbons are brown
            tint = (0.42, 0.34, 0.16) if old else rng.choice(((0.24, 0.38, 0.22), (0.31, 0.45, 0.24), (0.20, 0.33, 0.23)))
            vertices, normals, colors, triangles = [], [], [], []
            for row in range(rows + 1):
                up = row / rows
                middle = root + way * lean * up * up * height * 1.6 + UP * height * up * (1 - 0.12 * up * up)
                wide = side * (1 if row < rows else 0.4)
                shade = color.rgba(*(part * (0.45 + 0.65 * up) for part in tint), min(up * (height / 0.6), 1))
                vertices += [middle - wide, middle + wide]
                normals += [(way * 0.35 + UP).normalized()] * 2
                colors += [shade] * 2
                if row:
                    a = 2 * row - 2
                    triangles += [a, a + 1, a + 2, a + 1, a + 3, a + 2]
            mesh.add(vertices, normals, colors, triangles)


def add_scallop(
    mesh: MeshBuilder, hinge: Vec3, right: Vec3, up: Vec3, size: float, tint: RgbColor, bulge: float = 0.22, ribs: int = 9, is_hollow: bool = False,
    detail: int = 6,
) -> None:
    """The shell of a scallop, like a fan. hinge: its lower point; size: from there to the edge. is_hollow: its inner side is seen."""
    out = right.cross(up).normalized()
    out = out if out.dot(Vec3(1, 1, -1)) > 0 else -out  # to the camera
    half = 1.22  # radians from its middle to its side

    def point(u: float, v: float) -> Vec3:
        angle = (2 * u - 1) * half
        rib = cos(angle / half * pi * ribs)
        reach = size * v * (0.93 + 0.035 * rib * v) * (1 - 0.10 * abs(angle / half) ** 3)
        deep = bulge * size * sin(pi * min(v * 0.92 + 0.05, 1)) ** 0.8 * cos(angle * 0.95) ** 0.5
        ridge = 0.030 * size * rib * min(v * 1.4, 1)
        return hinge + right * sin(angle) * reach + up * cos(angle) * reach + out * ((-deep if is_hollow else deep) + ridge)

    def shade(u: float, v: float) -> RgbColor:
        groove = 0.80 + 0.20 * cos((2 * u - 1) * pi * ribs)
        return tuple(min(part * groove * (0.82 + 0.22 * v), 1) for part in tint)

    add_sheet(mesh, point, ribs * detail, 10, out, shade)
    for side in (-1, 1):  # its two small ears
        ear = [hinge, hinge + right * side * size * 0.24 + up * size * 0.02, hinge + right * side * size * 0.20 + up * size * 0.17, hinge + up * size * 0.16]
        mesh.add([corner + out * 0.01 for corner in ear], [out] * 4, [color.rgba(*tint, 1)] * 4, [0, 1, 2, 0, 2, 3])


def add_urchin(mesh: MeshBuilder, rng: random.Random, place: Vec3, size: float) -> None:
    dark = rng.choice(((0.13, 0.08, 0.14), (0.24, 0.10, 0.18)))
    for _ in range(60):
        way = random_vector(rng).normalized()
        way.y = abs(way.y)
        side = way.cross(random_vector(rng)).normalized() * size * 0.06
        mesh.add([place - side, place + side, place + way * size], [way] * 3, [color.rgba(*dark, 1)] * 3, [0, 1, 2])


def add_starfish(mesh: MeshBuilder, rng: random.Random, place: Vec3, size: float) -> None:
    turn, tint = rng.uniform(0, pi), rng.choice(((0.88, 0.28, 0.12), (0.80, 0.42, 0.20)))
    points = [place + UP * size * 0.24]
    for i in range(20):
        angle, reach = turn + 2 * pi * i / 20, (1.0, 0.60, 0.36, 0.60)[i % 4] * size
        points.append(place + Vec3(cos(angle) * reach, 0.012, sin(angle) * reach))
    triangles = [corner for i in range(20) for corner in (0, i + 1, (i + 1) % 20 + 1)]
    normals = [UP] + [((p - place).normalized() * 0.6 + UP).normalized() for p in points[1:]]
    mesh.add(points, normals, [color.rgba(*tint, 1)] + [color.rgba(*(part * 0.8 for part in tint), 1)] * 20, triangles)

"""The heavy stone under which Theseus found his sword."""
import random
from math import cos, exp, hypot, pi, sin

from ursina import Vec3, color

from client.world.meshes import MeshBuilder, smooth_normals
from client.world.pieces import add_rock
from client.world.terrain import smooth_noise

SIZE = Vec3(1.62, 1.14, 1.26)  # of the round shape from which the flat sides are cut off
MIDDLE = 0.46  # its height above the ground; the rest is under it
RINGS, SIDES = 100, 170
STONE, MOSS, EARTH = (0.70, 0.67, 0.60), (0.36, 0.43, 0.20), (0.36, 0.27, 0.19)
# Poseidon's trident, carved into the front, right of the middle. Lines between points (to the right, up).
CARVING = (
    ((0.70, 0.34), (0.70, 1.10)),
    ((0.48, 0.74), (0.92, 0.74)),
    ((0.48, 0.74), (0.48, 1.02)),
    ((0.92, 0.74), (0.92, 1.02)),
)
CARVING_WAY = 1.5 * pi + 0.55  # seen from above, this way from the middle; there the mesh is finer
LINE_WIDTH, LINE_DEPTH = 0.030, 0.035
# Flat sides, as if pieces had broken off: which way each one faces, and how far from the middle it is.
CUTS = (
    ((0.10, 0.10, -1), 0.755), ((-0.80, 0.25, -0.75), 0.84), ((1, 0.15, -0.45), 0.84), ((0.15, 1, -0.10), 0.80),
    ((-0.55, 0.85, 0.15), 0.84), ((0.75, 0.75, 0.10), 0.88), ((0.1, 0.45, 0.9), 0.82), ((-0.9, 0.1, 0.5), 0.86),
    ((0.05, 0.75, -0.75), 0.90),
)
WORN = 0.05  # how round the edges between them are


def make_boulder():
    mesh = MeshBuilder()
    cuts = [(Vec3(*way).normalized(), far) for way, far in CUTS]
    vertices, triangles = [], []
    for i in range(RINGS + 1):
        up = pi * i / RINGS
        for j in range(SIDES):
            around = 2 * pi * j / SIDES
            around -= 0.6 * sin(around - CARVING_WAY)
            way = Vec3(sin(up) * cos(around), cos(up), sin(up) * sin(around))
            vertices.append(_surface(way, cuts))
    for i in range(RINGS):
        for j in range(SIDES):
            a, b = i * SIDES + j, i * SIDES + (j + 1) % SIDES
            triangles += [a, a + SIDES, b, b, a + SIDES, b + SIDES]
    normals = smooth_normals(vertices, triangles)
    colors = [_tint(v, n) for v, n in zip(vertices, normals)]
    mesh.add(vertices, normals, colors, triangles)
    return mesh.build()


def make_pebbles():
    """Small stones around it, but not where the player stands."""
    mesh, rng = MeshBuilder(), random.Random(12)
    for x, z, size in (
        (-1.45, -0.75, 0.22), (-1.20, -1.02, 0.12), (1.42, -0.85, 0.17), (1.62, -0.35, 0.12), (1.35, 0.90, 0.24),
        (-1.40, 0.80, 0.20), (1.05, -1.12, 0.08),
    ):
        add_rock(mesh, rng, Vec3(x, size * 0.25, z), size, sides=14)
    return mesh.build()


def _surface(way: Vec3, cuts: list[tuple[Vec3, float]]) -> Vec3:
    far = 1.0
    for facing, distance in cuts:
        toward = way.dot(facing)
        if toward > 0.05:
            # A soft minimum: the edges between the flat sides are worn by the rain.
            flat = distance / toward
            far = min(far, flat) - max(WORN - abs(far - flat), 0) ** 2 / (4 * WORN)
    bumps = (smooth_noise(way.x * 3 + 20, way.z * 3 + way.y * 2 + 20, 3) - 0.5) * 0.07
    bumps += (smooth_noise(way.x * 9 + 40, way.z * 9 - way.y * 7 + 40, 5) - 0.5) * 0.035
    place = Vec3(way.x * SIZE.x, way.y * SIZE.y, way.z * SIZE.z) * (far + bumps)
    place.y += MIDDLE
    if way.z < 0:
        place.z += LINE_DEPTH * _carved(place)
    return place


def _carved(place: Vec3) -> float:
    """1 in the middle of a carved line, 0 away from it."""
    nearest = min(_distance_to_line(place.x, place.y, *line) for line in CARVING)
    return exp(-(nearest / LINE_WIDTH) ** 2)


def _distance_to_line(x: float, y: float, start: tuple[float, float], end: tuple[float, float]) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    part = min(max(((x - start[0]) * dx + (y - start[1]) * dy) / (dx * dx + dy * dy), 0), 1)
    return hypot(x - start[0] - dx * part, y - start[1] - dy * part)


def _tint(place: Vec3, normal: Vec3):
    """Moss grows on top and near the ground; the carved lines are dark. Earth sticks to what was under the ground."""
    patches = smooth_noise(place.x * 2.6 + 30, place.z * 2.6 + place.y * 1.7 + 30, 8)
    near_ground = max(1 - place.y / 0.35, 0)
    under = min(max(-place.y / 0.10, 0), 1)
    moss = min(max((patches - 0.5) * 3.2, 0), 1) * max(normal.y, near_ground, 0) * (1 - under)
    dark = 1 - 0.75 * (_carved(place) if normal.z < 0 else 0)
    tint = [(s + (m - s) * moss) * dark for s, m in zip(STONE, MOSS)]
    earthy = under * (0.55 + 0.45 * patches)
    return color.rgba(*(t + (e - t) * earthy for t, e in zip(tint, EARTH)), 1)

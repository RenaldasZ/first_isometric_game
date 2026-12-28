"""Simple pieces from which bigger things are built. Each one is added to a MeshBuilder."""
import random
from collections.abc import Callable
from math import cos, pi, sin

from ursina import Vec3, color

from client.world.meshes import MeshBuilder, smooth_normals
from client.world.shapes import lathe
from client.world.terrain import smooth_noise

RgbColor = tuple[float, float, float]
CLAY: RgbColor = (0.86, 0.50, 0.34)


def add_rock(mesh: MeshBuilder, rng: random.Random, position: Vec3, size: float, sides: int) -> None:
    """An uneven ball, flattened a little."""
    seed = rng.randrange(1000)
    rings = sides * 2 // 3
    gray = rng.uniform(0.62, 0.86)
    tint = color.rgba(gray, gray * 0.95, gray * 0.87, 1)
    stretch = Vec3(rng.uniform(0.8, 1.3), rng.uniform(0.55, 0.85), rng.uniform(0.8, 1.3))
    vertices, triangles = [], []
    for i in range(rings + 1):
        up = pi * i / rings
        for j in range(sides):
            around = 2 * pi * j / sides
            p = Vec3(sin(up) * cos(around), cos(up), sin(up) * sin(around))
            bumps = 0.65 + 0.6 * smooth_noise(p.x * 1.6 + p.y + 9, p.z * 1.6 - p.y + 9, seed)
            vertices.append(Vec3(p.x * stretch.x, p.y * stretch.y, p.z * stretch.z) * bumps * size)
    for i in range(rings):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            triangles += [a, a + sides, b, b, a + sides, b + sides]
    normals = smooth_normals(vertices, triangles)
    mesh.add([position + v for v in vertices], normals, [tint] * len(vertices), triangles)


def add_stick(
    mesh: MeshBuilder, points: list[Vec3], radii: list[float], tint: RgbColor, sides: int = 8
) -> None:
    """A round stick through the points, with its own thickness at each of them."""
    along = (points[-1] - points[0]).normalized()
    across = along.cross(Vec3(0, 0, 1) if abs(along.z) < 0.9 else Vec3(1, 0, 0)).normalized()
    other = along.cross(across).normalized()
    vertices, normals, triangles = [], [], []
    for point, radius in zip(points, radii):
        for side in range(sides):
            angle = 2 * pi * side / sides
            outward = across * cos(angle) + other * sin(angle)
            vertices.append(point + outward * radius)
            normals.append(outward)
    for i in range(0, len(vertices) - sides, sides):
        for side in range(sides):
            a, b = i + side, i + (side + 1) % sides
            triangles += [a, a + sides, b, b, a + sides, b + sides]
    for end, way in ((0, -along), (len(points) - 1, along)):  # close both ends
        first = len(vertices)
        vertices += vertices[end * sides:(end + 1) * sides]
        normals += [way] * sides
        for side in range(1, sides - 1):
            triangles += [first, first + side, first + side + 1]
    mesh.add(vertices, normals, [color.rgba(*tint, 1)] * len(vertices), triangles)


def add_box(mesh: MeshBuilder, center: Vec3, size: Vec3, tint: RgbColor) -> None:
    half = size / 2
    for axis in (Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1)):
        for sign in (-1, 1):
            u, v = Vec3(axis.y, axis.z, axis.x), Vec3(axis.z, axis.x, axis.y)
            corners = [
                axis * sign + u * a + v * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            mesh.add(
                [center + Vec3(c.x * half.x, c.y * half.y, c.z * half.z) for c in corners],
                [axis * sign] * 4, [color.rgba(*tint, 1)] * 4, [0, 1, 2, 0, 2, 3],
            )


def add_sheet(
    mesh: MeshBuilder, point: Callable[[float, float], Vec3], columns: int, rows: int,
    outward: Vec3, tint: Callable[[float, float], RgbColor],
) -> None:
    """Any bent surface: point(u, v) and tint(u, v) describe it, where u and v go from 0 to 1.

    outward says which of its two sides is the outer one.
    """
    vertices, normals, colors, triangles = [], [], [], []
    e = 0.002
    for row in range(rows + 1):
        for column in range(columns + 1):
            u, v = column / columns, row / rows
            vertices.append(point(u, v))
            slope_u, slope_v = point(u + e, v) - point(u - e, v), point(u, v + e) - point(u, v - e)
            normal = slope_u.cross(slope_v).normalized()
            if not normal.length():  # at a sharp point there is no surface to measure
                normal = outward
            normals.append(normal if normal.dot(outward) >= 0 else -normal)
            colors.append(color.rgba(*tint(u, v), 1))
    width = columns + 1
    for row in range(rows):
        for column in range(columns):
            a = row * width + column
            triangles += [a, a + width, a + 1, a + 1, a + width, a + width + 1]
    mesh.add(vertices, normals, colors, triangles)


def add_jar(mesh: MeshBuilder, position: Vec3, size: float) -> None:
    """A clay jar for water or oil, about 65 cm high when size is 1."""
    outline = [(0, 0), (0.07, 0.01), (0.15, 0.16), (0.19, 0.32), (0.15, 0.46), (0.07, 0.54),
               (0.065, 0.62), (0.095, 0.66), (0.07, 0.66), (0.05, 0.60), (0, 0.58)]
    jar = lathe([(radius * size, height * size) for radius, height in outline], 20)
    tint = color.rgba(*(part * (0.8 + 0.2 * size) for part in CLAY), 1)
    mesh.add(
        [position + v for v in jar.vertices], list(jar.normals),
        [tint] * len(jar.vertices), list(jar.triangles),
    )

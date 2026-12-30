"""Big walls of rock: the cliff over the meadow, and the inside of the cave."""
from collections.abc import Callable

from ursina import Entity, Vec3, color

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor
from client.world.shaders import stone_shader
from client.world.terrain import smooth_noise

ROCK: RgbColor = (0.62, 0.59, 0.53)
ARCH_POWER = 2.6  # 2 = the opening is a half of an oval, more = with fuller corners
ARCH_EDGE = (0.74, 1.04)  # where the rock begins to bend inward, and where it is flat again; 1 = the edge of the opening


def roughness(along: float, height: float) -> float:
    """How far the rock goes in here, from 0 to about 1 tile: big bulges, layers of stone and small cracks."""
    big = smooth_noise(along * 0.55, height * 0.45, 11)
    layers = smooth_noise(along * 0.35 + 3, height * 1.9 + along * 0.25, 12)
    small = smooth_noise(along * 2.3, height * 2.6, 13)
    return 0.55 * big + 0.30 * layers + 0.15 * small


def inside_arch(aside: float, height: float, half_width: float, top: float) -> float:
    """1 deep in the opening of a cave, 0 outside it."""
    away = ((abs(aside) / half_width) ** ARCH_POWER + (max(height, 0) / top) ** ARCH_POWER) ** (1 / ARCH_POWER)
    first, last = ARCH_EDGE
    part = min(max((last - away) / (last - first), 0), 1)
    return part * part * (3 - 2 * part)


def steps(points: list[tuple[float, float]]) -> list[float]:
    """Numbers from (start, step) to the next start, and so on. The step of the last one does not matter."""
    numbers = []
    for (start, step), (end, _) in zip(points, points[1:]):
        count = max(round((end - start) / step), 1)
        numbers += [start + (end - start) * i / count for i in range(count)]
    return [*numbers, points[-1][0]]


def add_wall(
    parent: Entity, columns: list[float], rows: int, point: Callable[[float, int], Vec3],
    tint: Callable[[float, int, Vec3, Vec3], RgbColor],
) -> Entity:
    """point(column, row) goes along the wall to the right, as seen by whoever stands in front of it, and from its foot up.

    tint(column, row, place, normal) is the color there.
    """
    grid = [[point(column, row) for column in columns] for row in range(rows)]
    mesh, width = MeshBuilder(), len(columns)
    vertices, normals, colors, triangles = [], [], [], []
    for row, line in enumerate(grid):
        above, below = grid[min(row + 1, rows - 1)], grid[max(row - 1, 0)]
        for i, place in enumerate(line):
            normal = (line[min(i + 1, width - 1)] - line[max(i - 1, 0)]).cross(above[i] - below[i])
            normal = -normal.normalized() if normal.length() > 1e-6 else Vec3(0, 1, 0)
            vertices.append(place)
            normals.append(normal)
            colors.append(color.rgba(*tint(columns[i], row, place, normal), 1))
            if row and i:
                a = row * width + i
                triangles += [a - width - 1, a - width, a - 1, a - 1, a - width, a]
    mesh.add(vertices, normals, colors, triangles)
    return Entity(parent=parent, model=mesh.build(), shader=stone_shader, double_sided=True)

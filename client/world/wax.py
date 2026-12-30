"""Combs of wax with honey, in the hollow tree and in the hand."""
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.world.meshes import MeshBuilder
from client.world.plants import leaf_entity

WAX, HONEY = (0.88, 0.66, 0.26), (0.62, 0.34, 0.07)
CELL = 0.017  # tiles from the middle of a cell to its corner
DEPTH = 0.030


def add_comb(mesh: MeshBuilder, place: Vec3, across: Vec3, up: Vec3, columns: int, rows: int) -> None:
    """A thin plate of six-sided cells with uneven edges. Its middle is at place, and the cells are on both sides."""
    ahead = across.cross(up).normalized()
    for column in range(columns):
        for row in range(rows):
            x = (column - (columns - 1) / 2) * CELL * 1.5
            y = (row - (rows - 1) / 2 + (column % 2) / 2) * CELL * 1.75
            if (2 * x / (columns * CELL * 1.5)) ** 2 + (2 * y / (rows * CELL * 1.75)) ** 2 > 1.0 + 0.25 * sin(column * 5 + row * 3):
                continue
            middle = place + across * x + up * y
            corners = [across * cos(i * pi / 3) + up * sin(i * pi / 3) for i in range(6)]
            for side in (-1, 1):
                rim, floor = ahead * side * DEPTH / 2, ahead * side * DEPTH / 6
                outer = [middle + corner * CELL + rim for corner in corners]
                inner = [middle + corner * CELL * 0.72 + rim for corner in corners]
                deep = [middle + corner * CELL * 0.66 + floor for corner in corners]
                triangles = []
                for i in range(6):
                    j = (i + 1) % 6
                    triangles += [i, j, 6 + i, j, 6 + j, 6 + i, 6 + i, 6 + j, 12 + i, 6 + j, 12 + j, 12 + i]
                triangles += [12 + i for corner in range(1, 5) for i in (0, corner, corner + 1)]
                colors = [color.rgba(*WAX, 0)] * 12 + [color.rgba(*HONEY, 0)] * 6
                mesh.add(outer + inner + deep, [ahead * side] * 18, colors, triangles)


def make_wax(parent: Entity) -> Entity:
    """A piece that fits in the hand. It points up, like the fingers."""
    mesh = MeshBuilder()
    add_comb(mesh, Vec3(0, 0.05, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), 7, 7)
    return leaf_entity(parent, mesh)

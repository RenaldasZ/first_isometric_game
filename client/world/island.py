import random
from math import cos, pi, radians, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, color

from client.world.grass import Grass
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder, smooth_normals
from client.world.plants import Plants
from client.world.shaders import stone_shader, terrain_shader, water_shader
from client.world.shapes import lathe
from client.world.terrain import (
    BEACH, WATER_LEVEL, distance_outside_map, grassiness, ground_height, smooth_noise,
)
from shared.world import GRID_HEIGHT, GRID_WIDTH

DETAIL = 0.5  # distance between ground points, in tiles


def _surface_mesh(xs: list[float], zs: list[float], point, is_hidden=lambda corners: False) -> Mesh:
    """Build a sheet of triangles; point(x, z) returns the height, normal and color there.

    is_hidden(colors of four corners) says which squares to leave out.
    """
    vertices, normals, colors, triangles = [], [], [], []
    for z in zs:
        for x in xs:
            height, normal, tint = point(x, z)
            vertices.append(Vec3(x, height, z))
            normals.append(normal)
            colors.append(tint)
    row = len(xs)
    for i in range(len(zs) - 1):
        for j in range(row - 1):
            a = i * row + j
            if is_hidden([colors[a], colors[a + 1], colors[a + row], colors[a + row + 1]]):
                continue
            triangles += [a, a + row, a + 1, a + 1, a + row, a + row + 1]
    return Mesh(vertices=vertices, triangles=triangles, normals=normals, colors=colors)


def _axis(length: int, step: float) -> list[float]:
    count = int((length + 2 * BEACH) / step)
    return [-BEACH + i * step for i in range(count + 1)]


class Island(Entity):
    """The scenery: ground, sea, grass, rocks and ruins. The map itself stays flat and free."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(7)  # the same island for every player
        self._add_ground()
        self._add_sea()
        Grass(self)
        Plants(self)
        self._add_rocks()
        self._add_ruins()

    def _add_ground(self) -> None:
        def point(x: float, z: float):
            height = ground_height(x, z)
            e = 0.25
            normal = Vec3(
                ground_height(x - e, z) - ground_height(x + e, z), 2 * e,
                ground_height(x, z - e) - ground_height(x, z + e),
            ).normalized()
            wet = min(max((WATER_LEVEL + 0.16 - height) / 0.14, 0), 1)
            return height, normal, color.rgba(grassiness(x, z), wet, 0, 1)

        ground = Entity(
            parent=self, shader=terrain_shader,
            model=_surface_mesh(
                _axis(GRID_WIDTH, DETAIL), [-z for z in _axis(GRID_HEIGHT, DETAIL)], point
            ),
        )
        ground.hide(SUN_VIEW)  # shadows fall on it, but it has none of its own

    def _add_sea(self) -> None:
        def point(x: float, z: float):
            depth = min(max((WATER_LEVEL - ground_height(x, z)) / 1.6, 0), 1)
            open_sea = min(max((distance_outside_map(x, z) - 5) / (BEACH - 5), 0), 1)
            depth = max(depth, open_sea)
            return WATER_LEVEL, Vec3(0, 1, 0), color.rgba(depth, 0, 0, 1)

        def reach_horizon(axis: list[float]) -> list[float]:
            return [-150, *axis, axis[-1] + 150]

        sea = Entity(
            parent=self, shader=water_shader,
            model=_surface_mesh(
                reach_horizon(_axis(GRID_WIDTH, DETAIL)),
                [-z for z in reach_horizon(_axis(GRID_HEIGHT, DETAIL))], point,
                is_hidden=lambda corners: all(tint.r == 0 for tint in corners),  # under the land
            ),
        )
        sea.setTransparency(TransparencyAttrib.MAlpha)
        sea.hide(SUN_VIEW)

    def _beach_spot(self, nearest: float, farthest: float) -> tuple[float, float]:
        """A random place on the coast, outside the area where players walk."""
        while True:
            x = self.random.uniform(-BEACH, GRID_WIDTH + BEACH)
            z = -self.random.uniform(-BEACH, GRID_HEIGHT + BEACH)
            if nearest < distance_outside_map(x, z) < farthest:
                return x, z

    def _add_rocks(self) -> None:
        """Big ones on the coast, small pebbles everywhere: those do not block the way."""
        rng = self.random
        rocks = MeshBuilder()
        for _ in range(110):
            x, z = self._beach_spot(1.0, 6.0)
            size = rng.uniform(0.12, 0.35) if rng.random() < 0.7 else rng.uniform(0.5, 1.1)
            self._add_rock(rocks, Vec3(x, ground_height(x, z) - size * 0.15, z), size, sides=14)
        for _ in range(420):
            x, z = rng.uniform(-3, GRID_WIDTH + 3), -rng.uniform(-3, GRID_HEIGHT + 3)
            size = 0.02 + 0.06 * rng.random() ** 2
            self._add_rock(rocks, Vec3(x, ground_height(x, z), z), size, sides=7)
        Entity(parent=self, model=rocks.build(), shader=stone_shader)

    def _add_rock(self, mesh: MeshBuilder, position: Vec3, size: float, sides: int) -> None:
        """An uneven ball, flattened a little."""
        rng = self.random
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

    def _add_ruins(self) -> None:
        """Broken marble columns along the two far edges of the map."""
        rng = self.random
        marble = color.rgba(0.97, 0.94, 0.88, 1)
        ruins = MeshBuilder()
        spots = [(x, 1.6) for x in range(4, 22, 4)] + [(-1.6, -y) for y in range(4, 22, 4)]
        for x, z in spots:
            height = rng.choice((0.5, 1.2, 2.1, 3.0, 3.0))
            is_whole = height == 3.0
            base = [(0.46, 0), (0.46, 0.14), (0.40, 0.16), (0.40, 0.24), (0.20, 0.24)]
            shaft = [(0.31, 0.24), (0.27, height)]
            top = [(0.30, height), (0.42, height + 0.16), (0.42, height + 0.30), (0, height + 0.30)]
            tilt = 0 if is_whole else radians(rng.uniform(-5, 5))
            position = Vec3(x, ground_height(x, z) - 0.05, z)

            def place(v: Vec3) -> Vec3:
                return Vec3(v.x * cos(tilt) - v.y * sin(tilt), v.x * sin(tilt) + v.y * cos(tilt), v.z)

            for part in (
                lathe(base, 24), lathe(shaft, 40, flutes=0.09),
                lathe(top if is_whole else [(0.27, height), (0, height - 0.06)], 24),
            ):
                ruins.add(
                    [position + place(v) for v in part.vertices], [place(n) for n in part.normals],
                    [marble] * len(part.vertices), part.triangles,
                )
        Entity(parent=self, model=ruins.build(), shader=stone_shader, double_sided=True)

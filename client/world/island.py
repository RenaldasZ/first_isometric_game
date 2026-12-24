import random
from math import cos, floor, hypot, pi, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, color

from client.world.shaders import blade_shader, stone_shader, terrain_shader, water_shader
from client.world.shapes import lathe
from shared.world import GRID_HEIGHT, GRID_WIDTH

WATER_LEVEL = -0.35
DETAIL = 0.5  # distance between ground points, in tiles
BEACH = 12  # tiles of ground around the map; its outer part is under water
GRASS_TUFTS = 9000


def _smooth_noise(x: float, y: float, seed: int = 0) -> float:
    """Random values from 0 to 1 that change gradually from place to place."""
    def corner(cx: int, cy: int) -> float:
        value = sin(cx * 127.1 + cy * 311.7 + seed * 74.7) * 43758.5453
        return value - floor(value)

    cx, cy = floor(x), floor(y)
    fx, fy = x - cx, y - cy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = corner(cx, cy) * (1 - fx) + corner(cx + 1, cy) * fx
    bottom = corner(cx, cy + 1) * (1 - fx) + corner(cx + 1, cy + 1) * fx
    return top * (1 - fy) + bottom * fy


def _distance_outside_map(x: float, z: float) -> float:
    """0 on the map, growing with the distance from its edge."""
    dx = max(-x, x - GRID_WIDTH, 0)
    dz = max(z, -GRID_HEIGHT - z, 0)
    return hypot(dx, dz)


def _ground_height(x: float, z: float) -> float:
    """Flat on the map, then an uneven beach that slopes into the sea."""
    away = _distance_outside_map(x, z) - 0.6
    if away <= 0:
        return 0.0
    coast = 0.45 + 1.1 * _smooth_noise(x * 0.22, z * 0.22, seed=1)
    return max(-0.17 * away * coast, -3.0)


def _grassiness(x: float, z: float) -> float:
    """0 = sand, 1 = grass. The coast is always sandy."""
    patches = _smooth_noise(x * 0.14, z * 0.14, 2) * 0.65 + _smooth_noise(x * 0.4, z * 0.4, 3) * 0.35
    edge = min(x, GRID_WIDTH - x, -z, GRID_HEIGHT + z)
    inland = min(max((edge - 0.5) / 5, 0), 1)
    return min(max((patches - 0.30) * 3.2, 0), 1) * inland


def _surface_mesh(xs: list[float], zs: list[float], point) -> Mesh:
    """Build a sheet of triangles; point(x, z) returns the height, normal and color there."""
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
        self._add_grass()
        self._add_rocks()
        self._add_ruins()

    def _add_ground(self) -> None:
        def point(x: float, z: float):
            height = _ground_height(x, z)
            e = 0.25
            normal = Vec3(
                _ground_height(x - e, z) - _ground_height(x + e, z), 2 * e,
                _ground_height(x, z - e) - _ground_height(x, z + e),
            ).normalized()
            wet = min(max((WATER_LEVEL + 0.16 - height) / 0.14, 0), 1)
            return height, normal, color.rgba(_grassiness(x, z), wet, 0, 1)

        Entity(
            parent=self, shader=terrain_shader,
            model=_surface_mesh(
                _axis(GRID_WIDTH, DETAIL), [-z for z in _axis(GRID_HEIGHT, DETAIL)], point
            ),
        )

    def _add_sea(self) -> None:
        def point(x: float, z: float):
            depth = min(max((WATER_LEVEL - _ground_height(x, z)) / 1.6, 0), 1)
            open_sea = min(max((_distance_outside_map(x, z) - 5) / (BEACH - 5), 0), 1)
            depth = max(depth, open_sea)
            return WATER_LEVEL, Vec3(0, 1, 0), color.rgba(depth, 0, 0, 1)

        def reach_horizon(axis: list[float]) -> list[float]:
            return [-150, *axis, axis[-1] + 150]

        sea = Entity(
            parent=self, shader=water_shader,
            model=_surface_mesh(
                reach_horizon(_axis(GRID_WIDTH, DETAIL)),
                [-z for z in reach_horizon(_axis(GRID_HEIGHT, DETAIL))], point,
            ),
        )
        sea.setTransparency(TransparencyAttrib.MAlpha)

    def _add_grass(self) -> None:
        vertices, normals, colors, triangles = [], [], [], []
        rng = self.random
        for _ in range(GRASS_TUFTS):
            x, z = rng.uniform(0, GRID_WIDTH), -rng.uniform(0, GRID_HEIGHT)
            amount = _grassiness(x, z)
            if amount < 0.45 or rng.random() > amount:
                continue
            shade = rng.uniform(0.75, 1.15)
            for _ in range(5):
                angle, lean = rng.uniform(0, 2 * pi), rng.uniform(0.02, 0.10)
                height, width = rng.uniform(0.09, 0.24), rng.uniform(0.010, 0.018)
                bx, bz = x + rng.uniform(-0.09, 0.09), z + rng.uniform(-0.09, 0.09)
                side = Vec3(cos(angle) * width, 0, sin(angle) * width)
                base = Vec3(bx, 0, bz)
                tip = Vec3(bx + sin(angle) * lean, height, bz - cos(angle) * lean)
                first = len(vertices)
                vertices += [base - side, base + side, tip]
                normals += [Vec3(sin(angle), 1, -cos(angle)).normalized()] * 3
                dark = color.rgba(0.25 * shade, 0.29 * shade, 0.13 * shade, 0)
                light = color.rgba(0.52 * shade, 0.53 * shade, 0.29 * shade, 1)
                colors += [dark, dark, light]
                triangles += [first, first + 1, first + 2]
        blades = Entity(
            parent=self, shader=blade_shader, double_sided=True,
            model=Mesh(vertices=vertices, triangles=triangles, normals=normals, colors=colors),
        )
        blades.setTransparency(TransparencyAttrib.MNone)  # alpha means sway here, not opacity

    def _beach_spot(self, nearest: float, farthest: float) -> tuple[float, float]:
        """A random place on the coast, outside the area where players walk."""
        while True:
            x = self.random.uniform(-BEACH, GRID_WIDTH + BEACH)
            z = -self.random.uniform(-BEACH, GRID_HEIGHT + BEACH)
            if nearest < _distance_outside_map(x, z) < farthest:
                return x, z

    def _add_rocks(self) -> None:
        rng = self.random
        for _ in range(70):
            x, z = self._beach_spot(1.0, 6.0)
            size = rng.uniform(0.12, 0.35) if rng.random() < 0.7 else rng.uniform(0.5, 1.1)
            rock = self._rock_mesh(size)
            Entity(
                parent=self, model=rock, shader=stone_shader,
                position=(x, _ground_height(x, z) - size * 0.15, z),
            )

    def _rock_mesh(self, size: float) -> Mesh:
        """An uneven ball, flattened a little."""
        rng = self.random
        seed = rng.randrange(1000)
        rings, sides = 9, 14
        gray = rng.uniform(0.50, 0.66)
        tint = color.rgba(gray, gray * 0.95, gray * 0.87, 1)
        stretch = Vec3(rng.uniform(0.8, 1.3), rng.uniform(0.55, 0.85), rng.uniform(0.8, 1.3))
        vertices, triangles = [], []
        for i in range(rings + 1):
            up = pi * i / rings
            for j in range(sides):
                around = 2 * pi * j / sides
                p = Vec3(sin(up) * cos(around), cos(up), sin(up) * sin(around))
                bumps = 0.65 + 0.6 * _smooth_noise(p.x * 1.6 + p.y + 9, p.z * 1.6 - p.y + 9, seed)
                vertices.append(Vec3(p.x * stretch.x, p.y * stretch.y, p.z * stretch.z) * bumps * size)
        for i in range(rings):
            for j in range(sides):
                a, b = i * sides + j, i * sides + (j + 1) % sides
                triangles += [a, a + sides, b, b, a + sides, b + sides]
        mesh = Mesh(vertices=vertices, triangles=triangles, colors=[tint] * len(vertices))
        mesh.normals = _smooth_normals(vertices, triangles)
        mesh.generate()
        return mesh

    def _add_ruins(self) -> None:
        """Broken marble columns along the two far edges of the map."""
        rng = self.random
        spots = [(x, 1.6) for x in range(4, 22, 4)] + [(-1.6, -y) for y in range(4, 22, 4)]
        for x, z in spots:
            height = rng.choice((0.5, 1.2, 2.1, 3.0, 3.0))
            is_whole = height == 3.0
            base = [(0.46, 0), (0.46, 0.14), (0.40, 0.16), (0.40, 0.24), (0.20, 0.24)]
            shaft = [(0.31, 0.24), (0.27, height)]
            top = [(0.30, height), (0.42, height + 0.16), (0.42, height + 0.30), (0, height + 0.30)]
            ground = _ground_height(x, z) - 0.05
            parts = [
                lathe(base, 24), lathe(shaft, 40, flutes=0.09),
                lathe(top if is_whole else [(0.27, height), (0, height - 0.06)], 24),
            ]
            tilt = 0 if is_whole else rng.uniform(-5, 5)
            for mesh in parts:
                mesh.colors = [color.rgba(0.86, 0.83, 0.76, 1)] * len(mesh.vertices)
                mesh.generate()
                Entity(
                    parent=self, model=mesh, shader=stone_shader, position=(x, ground, z),
                    rotation_z=tilt, double_sided=True,
                )


def _smooth_normals(vertices: list[Vec3], triangles: list[int]) -> list[Vec3]:
    totals = [Vec3(0, 0, 0) for _ in vertices]
    center = sum(vertices, Vec3(0, 0, 0)) / len(vertices)
    for i in range(0, len(triangles), 3):
        a, b, c = triangles[i:i + 3]
        normal = (vertices[b] - vertices[a]).cross(vertices[c] - vertices[a])
        if normal.dot(vertices[a] - center) < 0:
            normal = -normal
        for index in (a, b, c):
            totals[index] += normal
    return [n.normalized() if n.length() else Vec3(0, 1, 0) for n in totals]

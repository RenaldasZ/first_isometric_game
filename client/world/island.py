import random
from math import cos, radians, sin

from ursina import Entity, Vec3, color

from client.world.grass import Grass
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder, surface_mesh
from client.world.pieces import add_rock
from client.world.plants import Plants
from client.world.sea import Sea
from client.world.shaders import stone_shader, terrain_shader
from client.world.shapes import lathe
from client.world.terrain import (
    BEACH, WATER_LEVEL, distance_outside_map, grassiness, ground_height,
)
from shared.world import GRID_HEIGHT, GRID_WIDTH

DETAIL = 0.5  # distance between ground points, in tiles


def _axis(length: int, step: float) -> list[float]:
    count = int((length + 2 * BEACH) / step)
    return [-BEACH + i * step for i in range(count + 1)]


class Island(Entity):
    """The scenery: ground, sea, grass, rocks and ruins. The map itself stays flat and free."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(7)  # the same island for every player
        self._add_ground()
        self.sea = Sea(self, _axis(GRID_WIDTH, DETAIL), [-z for z in _axis(GRID_HEIGHT, DETAIL)])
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
            model=surface_mesh(
                _axis(GRID_WIDTH, DETAIL), [-z for z in _axis(GRID_HEIGHT, DETAIL)], point
            ),
        )
        ground.hide(SUN_VIEW)  # shadows fall on it, but it has none of its own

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
            add_rock(rocks, rng, Vec3(x, ground_height(x, z) - size * 0.15, z), size, sides=14)
        for _ in range(420):
            x, z = rng.uniform(-3, GRID_WIDTH + 3), -rng.uniform(-3, GRID_HEIGHT + 3)
            size = 0.02 + 0.06 * rng.random() ** 2
            add_rock(rocks, rng, Vec3(x, ground_height(x, z), z), size, sides=7)
        Entity(parent=self, model=rocks.build(), shader=stone_shader)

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

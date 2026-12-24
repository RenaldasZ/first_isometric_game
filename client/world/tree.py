import random
from math import cos, pi, sin, sqrt

from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, clamp, color, time

from client.world.shaders import leaf_shader, stone_shader
from client.world.shapes import to_3d
from shared.world import Tile

FADED_OPACITY = 0.3
LEAVES_PER_TWIG = 60


class OliveTree(Entity):
    """An olive tree whose leaves turn see-through when they would hide the local player."""

    def __init__(self, tile: Tile) -> None:
        super().__init__(position=to_3d(*tile))
        self.tile = tile
        self.random = random.Random(11)  # the same tree for every player
        self.opacity = 1.0
        self._wood = {"vertices": [], "normals": [], "triangles": []}
        self._twigs: list[Vec3] = []

        self._grow(Vec3(0, -0.1, 0), Vec3(0.12, 1, 0.05).normalized(), 1.35, 0.27, 5)
        tint = color.rgba(0.50, 0.42, 0.33, 1)
        Entity(
            parent=self, shader=stone_shader, double_sided=True,
            model=Mesh(**self._wood, colors=[tint] * len(self._wood["vertices"])),
        )
        self.leaves = Entity(
            parent=self, shader=leaf_shader, double_sided=True, model=self._leaves_mesh()
        )
        self.leaves.setTransparency(TransparencyAttrib.MAlpha)
        self.leaves.set_shader_input("opacity", 1.0)

    def refresh(self, player_position: tuple[float, float] | None) -> None:
        hides_player = player_position is not None and self._is_behind(player_position)
        wanted = FADED_OPACITY if hides_player else 1.0
        if self.opacity != wanted:
            change = time.dt * 4
            self.opacity += clamp(wanted - self.opacity, -change, change)
            self.leaves.set_shader_input("opacity", self.opacity)

    def _is_behind(self, position: tuple[float, float]) -> bool:
        """Is this map position hidden by the leaves, as seen by the camera?"""
        dx, dy = position[0] - self.tile[0], position[1] - self.tile[1]
        sideways = abs(dx - dy) / sqrt(2)
        away = -(dx + dy) / sqrt(2)
        return sideways < 2.6 and 0.3 < away < 8.5

    def _grow(self, start: Vec3, direction: Vec3, length: float, radius: float, levels: int) -> None:
        """Add a branch, then smaller branches at its end."""
        rng = self.random
        points, radii = [start], [radius * (1.45 if levels == 5 else 1.0)]  # wide at the roots
        steps = 5
        for step in range(1, steps + 1):
            direction = (direction + self._random_vector() * 0.16).normalized()
            points.append(points[-1] + direction * (length / steps))
            radii.append(radius * (1 - 0.35 * step / steps))
        self._add_tube(points, radii)

        if levels <= 2:
            self._twigs += points[2:]
        if levels == 1:
            return
        turn = rng.uniform(0, 2 * pi)
        for i in range(3):
            angle = turn + 2 * pi * i / 3 + rng.uniform(-0.4, 0.4)
            outward = Vec3(cos(angle), 0, sin(angle))
            child = (direction * 0.75 + outward * rng.uniform(0.6, 0.95) + Vec3(0, 0.18, 0)).normalized()
            self._grow(points[-1], child, length * rng.uniform(0.62, 0.78), radii[-1] * 0.72, levels - 1)

    def _random_vector(self) -> Vec3:
        return Vec3(*(self.random.gauss(0, 1) for _ in range(3)))

    def _add_tube(self, points: list[Vec3], radii: list[float]) -> None:
        sides = 9
        wood = self._wood
        first = len(wood["vertices"])
        along = (points[-1] - points[0]).normalized()
        across = along.cross(Vec3(0.3, 0.1, 1)).normalized()
        other = along.cross(across).normalized()
        for point, radius in zip(points, radii):
            for side in range(sides):
                angle = 2 * pi * side / sides
                outward = across * cos(angle) + other * sin(angle)
                knots = 1 + 0.16 * sin(3 * angle + point.y * 5)
                wood["vertices"].append(point + outward * radius * knots)
                wood["normals"].append(outward)
        for i in range(len(points) - 1):
            for side in range(sides):
                a = first + i * sides + side
                b = first + i * sides + (side + 1) % sides
                wood["triangles"] += [a, a + sides, b, b, a + sides, b + sides]

    def _leaves_mesh(self) -> Mesh:
        rng = self.random
        center = sum(self._twigs, Vec3(0, 0, 0)) / len(self._twigs)
        size = max((twig - center).length() for twig in self._twigs)
        vertices, normals, colors, triangles = [], [], [], []
        twigs = rng.sample(self._twigs, min(len(self._twigs), 230))
        for twig in twigs:
            for _ in range(LEAVES_PER_TWIG):
                spot = twig + self._random_vector() * 0.17
                along = (self._random_vector() + Vec3(0, -0.3, 0)).normalized()
                across = along.cross(self._random_vector()).normalized()
                length, width = rng.uniform(0.05, 0.09), rng.uniform(0.014, 0.024)

                # Light the leaves as one round crown, darker toward the inside.
                outward = spot - center
                depth = min(outward.length() / size, 1)
                normal = (outward.normalized() + self._random_vector() * 0.3).normalized()
                shade = (0.45 + 0.55 * depth) * rng.uniform(0.8, 1.2)
                tint = color.rgba(0.56 * shade, 0.60 * shade, 0.42 * shade, 0.6)

                first = len(vertices)
                vertices += [
                    spot - along * length, spot + across * width,
                    spot + along * length, spot - across * width,
                ]
                normals += [normal] * 4
                colors += [tint] * 4
                triangles += [first, first + 1, first + 2, first, first + 2, first + 3]
        return Mesh(vertices=vertices, triangles=triangles, normals=normals, colors=colors)

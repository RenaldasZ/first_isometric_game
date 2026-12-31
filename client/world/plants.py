"""Leaves, bushes, cypresses and flowers."""
import random
from math import cos, pi, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.shaders import leaf_shader, wood_shader
from client.world.shapes import lathe
from client.world.sprays import UP, add_spray, add_tuft, spray_entity
from client.world.terrain import distance_outside_map, grassiness, ground_height
from shared.world import BLOCKED_TILES, GRID_HEIGHT, GRID_WIDTH

RgbColor = tuple[float, float, float]

BUSHES = 60
FLOWERS = 1500
MEADOW_TUFTS = 1300
MEADOW: tuple[tuple[str, float], ...] = (("grass", 0.46), ("daisies", 0.20), ("poppies", 0.14), ("asphodel", 0.08), ("lavender", 0.12))  # what grows, and how often
FLOWER_COLORS: list[RgbColor] = [(0.95, 0.92, 0.85), (0.95, 0.78, 0.22), (0.85, 0.16, 0.10), (0.62, 0.45, 0.80)]
CYPRESSES = [(1.5, 3.2, 1.0), (6, 3.4, 0.8), (13.7, 3.0, 1.1), (18.2, 3.2, 0.75),
             (-3.2, -2.5, 0.85), (-3.0, -10.3, 1.05), (-3.3, -14.2, 0.8)]  # x, z, size


def random_vector(rng: random.Random) -> Vec3:
    return Vec3(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))


def add_leaves(
    mesh: MeshBuilder, rng: random.Random, spots: list[Vec3], center: Vec3, tint: RgbColor,
    length: tuple[float, float] = (0.05, 0.09), width: tuple[float, float] = (0.014, 0.024),
    rise: float = -0.3, sway: float = 0.6,
) -> None:
    """Add one leaf at every spot. They are lit as one round crown, darker toward the inside.

    rise says where the leaves point: above 0 up, below 0 down.
    """
    size = max((spot - center).length() for spot in spots)
    for spot in spots:
        along = (random_vector(rng) + Vec3(0, rise, 0)).normalized()
        across = along.cross(random_vector(rng)).normalized()
        along, across = along * rng.uniform(*length), across * rng.uniform(*width)

        outward = spot - center
        normal = (outward.normalized() + random_vector(rng) * 0.3).normalized()
        shade = (0.45 + 0.55 * outward.length() / size) * rng.uniform(0.8, 1.2)
        mesh.add(
            [spot - along, spot + across, spot + along, spot - across], [normal] * 4,
            [color.rgba(*(part * shade for part in tint), sway)] * 4, [0, 1, 2, 0, 2, 3],
        )


def leaf_entity(parent: Entity, mesh: MeshBuilder) -> Entity:
    leaves = Entity(parent=parent, shader=leaf_shader, double_sided=True, model=mesh.build())
    leaves.setTransparency(TransparencyAttrib.MNone)  # alpha means sway here, not opacity
    leaves.set_shader_input("opacity", 1.0)
    return leaves


def add_flower(mesh: MeshBuilder, rng: random.Random, top: Vec3, petal: RgbColor) -> None:
    up, green, sway = Vec3(0, 1, 0), (0.35, 0.45, 0.18), 0.5
    root, side = Vec3(top.x, 0, top.z), Vec3(0.005, 0, 0.005)
    mesh.add(
        [root - side, root + side, top], [up] * 3,
        [color.rgba(*green, 0)] * 2 + [color.rgba(*green, sway)], [0, 1, 2],
    )
    size, turn = rng.uniform(0.030, 0.048), rng.uniform(0, 2 * pi)
    points, triangles = [top], []
    for i in range(10):  # tips and gaps of five petals
        angle = turn + pi * i / 5
        reach = size if i % 2 else size * 0.55
        points.append(top + Vec3(cos(angle) * reach, 0.008, sin(angle) * reach))
        triangles += [0, i + 1, (i + 1) % 10 + 1]
    middle = color.rgba(0.80, 0.55, 0.10, sway)
    mesh.add(points, [up] * 11, [middle] + [color.rgba(*petal, sway)] * 10, triangles)


class Plants(Entity):
    """Everything that grows on the island, except for grass and the olive tree."""

    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent)
        self.random = random.Random(21)  # the same plants for every player
        self._add_bushes()
        self._add_flowers()
        self._add_tufts()
        self._add_cypresses()

    def _add_bushes(self) -> None:
        """Dry bushes on the beach, outside the area where players walk."""
        rng = self.random
        mesh = MeshBuilder()
        planted = 0
        while planted < BUSHES:
            x, z = rng.uniform(-4, GRID_WIDTH + 4), -rng.uniform(-4, GRID_HEIGHT + 4)
            if not 0.7 < distance_outside_map(x, z) < 1.9:
                continue
            planted += 1
            size = rng.uniform(0.16, 0.42)
            center = Vec3(x, ground_height(x, z), z)
            kind = rng.choice(("dry_grass", "dry_grass", "shrub", "lavender", "oleander"))
            add_tuft(mesh, rng, center, size * (3.0 if kind == "oleander" else 2.1), kind, sheets=3)
        spray_entity(self, mesh)

    def _add_flowers(self) -> None:
        rng = self.random
        mesh = MeshBuilder()
        planted = 0
        while planted < FLOWERS:
            # Flowers like company: plant them in small groups of one color.
            group_x, group_z = rng.uniform(0, GRID_WIDTH), -rng.uniform(0, GRID_HEIGHT)
            petal = rng.choice(FLOWER_COLORS)
            for _ in range(rng.randint(3, 11)):
                x, z = group_x + rng.gauss(0, 0.5), group_z + rng.gauss(0, 0.5)
                if grassiness(x, z) > 0.7:
                    add_flower(mesh, rng, Vec3(x, rng.uniform(0.11, 0.20), z), petal)
                planted += 1
        leaf_entity(self, mesh).hide(SUN_VIEW)  # too small for a visible shadow

    def _add_tufts(self) -> None:
        """High grass and flowers of the meadow, in groups of one kind."""
        rng, mesh, planted = self.random, MeshBuilder(), 0
        while planted < MEADOW_TUFTS:
            group_x, group_z = rng.uniform(0, GRID_WIDTH), -rng.uniform(0, GRID_HEIGHT)
            kind = rng.choices([name for name, _ in MEADOW], [often for _, often in MEADOW])[0]
            for _ in range(rng.randint(2, 7)):
                planted += 1
                x, z = group_x + rng.gauss(0, 0.6), group_z + rng.gauss(0, 0.6)
                near = {(int(x + a), int(-z + b)) for a in (-0.5, 0, 0.5) for b in (-0.5, 0, 0.5)}
                if grassiness(x, z) > 0.72 and not near & BLOCKED_TILES:
                    add_tuft(mesh, rng, Vec3(x, ground_height(x, z) - 0.02, z), rng.uniform(0.30, 0.50), kind)
        spray_entity(self, mesh, has_shadow=False)

    def _add_cypresses(self) -> None:
        """Tall dark trees behind the ruins."""
        places = [(Vec3(x, ground_height(x, z), z), size) for x, z, size in CYPRESSES]
        add_cypresses(self, self.random, places)


def add_cypresses(parent: Entity, rng: random.Random, places: list[tuple[Vec3, float]]) -> None:
    """All are copies of one. places: where they grow, and in what sizes."""
    height = 3.6
    mesh = MeshBuilder()
    count = 230
    for i in range(count):
        up, angle = (i + 0.5) / count * 0.86, i * 2.39996
        # A slim drop: widest at one third of the height, pointed at the top.
        radius = 0.40 * min(1, (up * 3.2 + 0.25)) * (1 - up) ** 0.55 * rng.uniform(0.75, 1.0)
        out = Vec3(cos(angle), 0, sin(angle))
        size, warm = rng.uniform(0.52, 0.78) * (1 - 0.35 * up), rng.uniform(0.85, 1.2)
        add_spray(
            mesh, out * radius * 0.75 + UP * (0.12 + up * height), UP + out * rng.uniform(0.12, 0.34), out + UP * 0.25, size, "cypress",
            (warm, warm, warm), out + UP * 0.35, (0.50, 1.12), 0.0, (0.25 * up, 0.3 * up + 0.05), 0.72,
        )
    leaves = spray_entity(parent, mesh)
    trunk_shape = lathe([(0.11, -0.3), (0.08, 0.6)], 8)
    trunk_shape.colors = [color.rgba(0.6, 0.56, 0.5, 1)] * len(trunk_shape.vertices)
    trunk_shape.generate()
    trunk = Entity(parent=leaves, model=trunk_shape, shader=wood_shader)
    trunk.set_shader_input("grain_size", 0.7)

    for foot, size in places:
        place = parent.attachNewNode("cypress")
        place.setPos(foot)
        place.setScale(size)
        leaves.instanceTo(place)
    leaves.detachNode()  # only the copies are drawn

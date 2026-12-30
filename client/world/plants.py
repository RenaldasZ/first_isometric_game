"""Leaves, bushes, cypresses and flowers."""
import random
from math import cos, pi, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.shaders import leaf_shader, wood_shader
from client.world.shapes import lathe
from client.world.terrain import distance_outside_map, grassiness, ground_height
from shared.world import GRID_HEIGHT, GRID_WIDTH

RgbColor = tuple[float, float, float]

BUSHES = 60
FLOWERS = 1500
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
            spots = []
            for _ in range(int(900 * size)):
                way = random_vector(rng).normalized()
                way.y = abs(way.y) * 0.8
                spots.append(center + way * size * rng.uniform(0.45, 1.0))
            tint = rng.choice([(0.50, 0.55, 0.34), (0.60, 0.56, 0.36), (0.42, 0.50, 0.30)])
            add_leaves(mesh, rng, spots, center, tint, rise=0.8, sway=0.2)
        leaf_entity(self, mesh)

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

    def _add_cypresses(self) -> None:
        """Tall dark trees behind the ruins."""
        places = [(Vec3(x, ground_height(x, z), z), size) for x, z, size in CYPRESSES]
        add_cypresses(self, self.random, places)


def add_cypresses(parent: Entity, rng: random.Random, places: list[tuple[Vec3, float]]) -> None:
    """All are copies of one. places: where they grow, and in what sizes."""
    height = 3.6
    mesh = MeshBuilder()
    spots = []
    while len(spots) < 5200:
        up = rng.random()
        # A slim drop: widest at one third of the height, pointed at the top.
        radius = 0.46 * min(1, (up * 3.2 + 0.25)) * (1 - up) ** 0.55
        angle, part = rng.uniform(0, 2 * pi), rng.uniform(0.6, 1.0)
        radius *= part * (1 + 0.14 * sin(angle * 3 + up * 9))
        spots.append(Vec3(cos(angle) * radius, 0.25 + up * height, sin(angle) * radius))
    # Light every height on its own, or only the tip and the bottom would be bright.
    for level in range(12):
        low = 0.25 + height * level / 12
        part = [s for s in spots if low <= s.y < low + height / 12]
        add_leaves(
            mesh, rng, part, Vec3(0, low, 0), (0.25, 0.36, 0.20), (0.05, 0.10), (0.012, 0.022),
            rise=2.5, sway=0.3 * level / 12,
        )
    leaves = leaf_entity(parent, mesh)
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

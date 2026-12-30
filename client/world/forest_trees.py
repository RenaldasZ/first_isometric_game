"""The tall trees of the forest, oaks with wide crowns and straight pines, and the olives of Crete."""
import random
from dataclasses import dataclass
from math import cos, exp, hypot, pi, remainder, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, color

from client.world.meshes import MeshBuilder, smooth_normals
from client.world.pieces import RgbColor, add_stick
from client.world.plants import add_leaves, leaf_entity, random_vector
from client.world.shaders import crown_shader, trunk_shader
from client.world.wax import add_comb

OAK_BARK: RgbColor = (0.47, 0.45, 0.40)
PINE_BARK: RgbColor = (0.60, 0.47, 0.38)
OAK_LEAVES: tuple[RgbColor, ...] = ((0.36, 0.49, 0.19), (0.43, 0.53, 0.20), (0.31, 0.45, 0.21))
PINE_LEAVES: tuple[RgbColor, ...] = ((0.23, 0.38, 0.23), (0.27, 0.41, 0.22))
OLIVE_BARK: RgbColor = (0.58, 0.56, 0.51)
OLIVE_LEAVES: tuple[RgbColor, ...] = ((0.50, 0.55, 0.38), (0.46, 0.52, 0.34))
SIDES = 10
HOLLOW = Vec3(0.40, 1.20, 0)  # the middle of the hole in the tree of the bees, from the foot of the tree. It looks to the right
HOLLOW_WIDTH, HOLLOW_HEIGHT, HOLLOW_DEPTH = 0.17, 0.27, 0.26  # half of the first two; tiles


@dataclass
class Tree:
    shape: Entity
    height: float  # of the trunk
    crown: list[tuple[Vec3, Vec3]]  # middle and size of every cloud of leaves


def make_oak(rng: random.Random) -> Tree:
    """About 7 tiles high."""
    wood, leaves, tint = MeshBuilder(), MeshBuilder(), rng.choice(OAK_LEAVES)
    fork = Vec3(rng.uniform(-0.3, 0.3), rng.uniform(2.5, 3.1), rng.uniform(-0.3, 0.3))
    _add_trunk(wood, rng, fork, 0.34, 0.24, OAK_BARK)
    turn = rng.uniform(0, 2 * pi)
    ends = [fork + Vec3(rng.uniform(-0.4, 0.4), rng.uniform(2.7, 3.2), rng.uniform(-0.4, 0.4))]
    for i in range(6):
        angle = turn + 2 * pi * i / 6 + rng.uniform(-0.3, 0.3)
        reach, rise = rng.uniform(1.2, 1.9), rng.uniform(1.0, 2.3)
        ends.append(fork + Vec3(cos(angle) * reach, rise, sin(angle) * reach))
    for end in ends:
        middle = fork + (end - fork) * 0.5 + Vec3(0, -0.12, 0) + random_vector(rng) * 0.08
        add_stick(wood, [fork - Vec3(0, 0.15, 0), middle, end], [0.15, 0.10, 0.04], OAK_BARK, 7)
        for _ in range(3):
            twig = end + random_vector(rng) * 0.42
            add_stick(wood, [middle + (end - middle) * rng.random(), twig], [0.05, 0.015], OAK_BARK, 5)
        _add_cloud(leaves, rng, end, Vec3(1.15, 0.72, 1.15) * rng.uniform(0.85, 1.12), 400, tint, (0.085, 0.14), (0.042, 0.066))
    return Tree(_join(wood, leaves, 1.1), fork.y, [(end, Vec3(1.15, 0.72, 1.15)) for end in ends])


def make_olive(rng: random.Random) -> Tree:
    """Old and low, about 3 tiles high, with a twisted trunk."""
    wood, leaves, tint = MeshBuilder(), MeshBuilder(), rng.choice(OLIVE_LEAVES)
    fork = Vec3(rng.uniform(-0.25, 0.25), rng.uniform(0.95, 1.25), rng.uniform(-0.25, 0.25))
    _add_trunk(wood, rng, fork, 0.27, 0.20, OLIVE_BARK, is_mossy=False)
    turn, crown = rng.uniform(0, 2 * pi), []
    for i in range(6):
        angle = turn + 2 * pi * i / 6 + rng.uniform(-0.3, 0.3)
        reach, rise = rng.uniform(0.55, 1.05), rng.uniform(0.6, 1.45)
        end = fork + Vec3(cos(angle) * reach, rise, sin(angle) * reach)
        middle = fork + (end - fork) * 0.5 + random_vector(rng) * 0.09
        add_stick(wood, [fork - Vec3(0, 0.15, 0), middle, end], [0.12, 0.07, 0.02], OLIVE_BARK, 7)
        for _ in range(3):
            add_stick(wood, [middle + (end - middle) * rng.random(), end + random_vector(rng) * 0.28], [0.03, 0.008], OLIVE_BARK, 5)
        size = Vec3(0.66, 0.46, 0.66) * rng.uniform(0.85, 1.15)
        _add_cloud(leaves, rng, end, size, 520, tint, (0.055, 0.095), (0.015, 0.026))
        crown.append((end, size))
    return Tree(_join(wood, leaves, 0.7), fork.y, crown)


def make_hollow_oak(rng: random.Random) -> Tree:
    """Old and thick, with dry branches, few leaves and a hole where bees live."""
    wood, leaves, tint = MeshBuilder(), MeshBuilder(), OAK_LEAVES[2]
    fork = Vec3(0.10, 2.9, 0.05)
    _add_hollow_trunk(wood, rng, fork)
    ends = []
    for i in range(6):
        angle = 0.5 + 2 * pi * i / 6 + rng.uniform(-0.3, 0.3)
        reach, rise = rng.uniform(1.1, 1.7), rng.uniform(1.0, 2.2)
        end = fork + Vec3(cos(angle) * reach, rise, sin(angle) * reach)
        middle = fork + (end - fork) * 0.5 + Vec3(0, -0.15, 0) + random_vector(rng) * 0.12
        add_stick(wood, [fork - Vec3(0, 0.25, 0), middle, end], [0.20, 0.12, 0.03], OAK_BARK, 7)
        for _ in range(3):
            add_stick(wood, [middle + (end - middle) * rng.random(), end + random_vector(rng) * 0.5], [0.05, 0.012], OAK_BARK, 5)
        if i != 1:  # one branch is dry
            ends.append(end)
            _add_cloud(leaves, rng, end, Vec3(0.95, 0.62, 0.95), 260, tint, (0.085, 0.14), (0.042, 0.066))
    stump = Vec3(-0.30, 2.0, -0.25)  # of a branch that a storm has broken
    add_stick(wood, [stump * 0.8 + Vec3(0, 0.3, 0), stump + Vec3(-0.35, 0.35, -0.2)], [0.13, 0.09], OAK_BARK, 7)
    tree = Tree(_join(wood, leaves, 1.1), fork.y, [(end, Vec3(0.95, 0.62, 0.95)) for end in ends])
    combs = MeshBuilder()
    for aside, down in ((-0.075, 0.02), (0.0, -0.03), (0.075, 0.01)):  # they hang from the upper edge, side by side
        add_comb(combs, HOLLOW + Vec3(-0.13, 0.07 + down, aside), Vec3(1, 0, 0), Vec3(0, 1, 0), 9, 10)
    leaf_entity(tree.shape, combs)
    return tree


def make_pine(rng: random.Random) -> Tree:
    """About 9 tiles high. Its lower part has no branches: there is too little light under the others."""
    wood, leaves, tint = MeshBuilder(), MeshBuilder(), rng.choice(PINE_LEAVES)
    top = Vec3(rng.uniform(-0.25, 0.25), rng.uniform(8.3, 9.2), rng.uniform(-0.25, 0.25))
    _add_trunk(wood, rng, top, 0.27, 0.05, PINE_BARK)
    for _ in range(5):  # dry stumps of old branches
        part, angle = rng.uniform(0.18, 0.42), rng.uniform(0, 2 * pi)
        start = top * part
        add_stick(wood, [start, start + Vec3(cos(angle) * 0.5, 0.1, sin(angle) * 0.5)], [0.035, 0.012], PINE_BARK, 5)
    levels, crown = 8, []
    for level in range(levels):
        part = 0.46 + 0.52 * level / (levels - 1)
        reach = 1.75 * (1 - part) ** 0.6 * rng.uniform(0.9, 1.15) + 0.18
        turn, branches = rng.uniform(0, 2 * pi), 5 if level < levels - 2 else 3
        for i in range(branches):
            angle = turn + 2 * pi * i / branches + rng.uniform(-0.25, 0.25)
            start = top * part
            end = start + Vec3(cos(angle) * reach, rng.uniform(-0.25, 0.05), sin(angle) * reach)
            add_stick(wood, [start, end], [0.045, 0.012], PINE_BARK, 5)
            for share in (0.55, 1.0):
                size, middle = Vec3(0.50, 0.17, 0.50) * (0.62 + 0.5 * reach), start + (end - start) * share
                _add_cloud(leaves, rng, middle, size, 46, tint, (0.13, 0.21), (0.020, 0.030), rise=0.8)
                crown.append((middle, size))
    return Tree(_join(wood, leaves, 0.9), top.y * 0.9, crown)


def add_shadow(mesh: MeshBuilder, rng: random.Random, tree: Tree, place: Vec3, size: float) -> None:
    """What the sun sees instead of the tree: far fewer and bigger leaves. Its shadow looks the same."""
    white, up = color.rgba(1, 1, 1, 0), Vec3(0, 1, 0)
    add_stick(mesh, [place, place + up * tree.height * size], [0.30 * size, 0.18 * size], (1, 1, 1), 5)
    leaves = 150 // len(tree.crown) + 1
    for middle, reach in tree.crown:
        for _ in range(leaves):
            way = random_vector(rng).normalized() * rng.random() ** 0.45
            spot = place + (middle + Vec3(way.x * reach.x, way.y * reach.y, way.z * reach.z)) * size
            along = random_vector(rng).normalized()
            across = along.cross(random_vector(rng)).normalized() * 0.20
            along *= 0.30
            mesh.add([spot - along, spot + across, spot + along, spot - across], [up] * 4, [white] * 4, [0, 1, 2, 0, 2, 3])


def _add_trunk(mesh: MeshBuilder, rng: random.Random, top: Vec3, low: float, high: float, tint: RgbColor, is_mossy: bool = True) -> None:
    """Wide roots, small bends. From (0, 0, 0) to the top."""
    steps, vertices, normals, triangles = 14, [], [], []
    phase, bend = rng.uniform(0, 2 * pi), rng.uniform(0, 2 * pi)
    for step in range(steps + 1):
        part = (step / steps) ** 1.6  # more rings near the roots
        center = top * part + Vec3(cos(bend), 0, sin(bend)) * 0.10 * sin(part * pi * 2)
        height = top.y * part
        radius = low + (high - low) * part
        roots = 0.75 * max(1 - height / 0.7, 0) ** 2
        for side in range(SIDES):
            angle = 2 * pi * side / SIDES
            bumps = 1 + 0.07 * sin(3 * angle + phase + height) + roots * (0.65 + 0.6 * sin(4 * angle + phase))
            outward = Vec3(cos(angle), 0, sin(angle))
            vertices.append(center + outward * radius * bumps - Vec3(0, 0.12 if step == 0 else 0, 0))
            normals.append(outward)
    for i in range(steps):
        for side in range(SIDES):
            a, b = i * SIDES + side, i * SIDES + (side + 1) % SIDES
            triangles += [a, a + SIDES, b, b, a + SIDES, b + SIDES]
    mesh.add(vertices, normals, [_mossy(tint, v.y) if is_mossy else color.rgba(*tint, 1) for v in vertices], triangles)


def _add_hollow_trunk(mesh: MeshBuilder, rng: random.Random, top: Vec3) -> None:
    """Like the others, but with many more points, so there can be a hole with a swollen edge in it."""
    sides, steps = 56, 64
    phase = rng.uniform(0, 2 * pi)
    vertices, colors, triangles = [], [], []
    for step in range(steps + 1):
        part = (step / steps) ** 1.25
        height = top.y * part
        center = top * part + Vec3(0, 0, 0.05 * sin(part * pi * 2))
        radius = 0.43 - 0.13 * part
        roots = 0.55 * max(1 - height / 0.6, 0) ** 2
        for side in range(sides):
            angle = 2 * pi * side / sides
            bumps = 1 + 0.05 * sin(3 * angle + phase + height) + 0.025 * sin(9 * angle + 3 * height + phase)
            bumps += roots * (0.65 + 0.6 * sin(5 * angle + phase))
            away = hypot((height - HOLLOW.y) / HOLLOW_HEIGHT, remainder(angle, 2 * pi) * radius / HOLLOW_WIDTH)  # 1 = the edge
            deep = 1 - _smooth(0.72, 1.0, away)
            lip = 0.045 * exp(-((away - 1.18) / 0.22) ** 2)
            outward = Vec3(cos(angle), 0, sin(angle))
            vertices.append(center + outward * (radius * bumps + lip - HOLLOW_DEPTH * deep) - Vec3(0, 0.12 if step == 0 else 0, 0))
            dark = 1 - 0.93 * deep
            tint = _mossy(OAK_BARK, height)
            colors.append(color.rgba(tint[0] * dark, tint[1] * dark * (1 - 0.1 * deep), tint[2] * dark * (1 - 0.2 * deep), 1))
    for i in range(steps):
        for side in range(sides):
            a, b = i * sides + side, i * sides + (side + 1) % sides
            triangles += [a, a + sides, b, b, a + sides, b + sides]
    mesh.add(vertices, smooth_normals(vertices, triangles), colors, triangles)


def _smooth(low: float, high: float, value: float) -> float:
    """From 0 to 1, without corners."""
    part = min(max((value - low) / (high - low), 0), 1)
    return part * part * (3 - 2 * part)


def _mossy(tint: RgbColor, height: float):
    """The bark is green near the ground."""
    moss = max(1 - height / 1.1, 0) * 0.75
    return color.rgba(*(bark + (green - bark) * moss for bark, green in zip(tint, (0.36, 0.44, 0.20))), 1)


def _add_cloud(
    mesh: MeshBuilder, rng: random.Random, center: Vec3, size: Vec3, count: int, tint: RgbColor,
    length: tuple[float, float], width: tuple[float, float], rise: float = -0.3,
) -> None:
    """Leaves around the end of a branch."""
    spots = []
    for _ in range(count):
        way = random_vector(rng).normalized() * rng.random() ** 0.45
        spots.append(center + Vec3(way.x * size.x, way.y * size.y, way.z * size.z))
    add_leaves(mesh, rng, spots, center - Vec3(0, size.y * 0.6, 0), tint, length, width, rise, sway=0.5)


def _join(wood: MeshBuilder, leaves: MeshBuilder, grain: float) -> Entity:
    tree = Entity(double_sided=True, shader=trunk_shader, model=wood.build())
    tree.set_shader_input("grain_size", grain)
    crown = Entity(parent=tree, double_sided=True, shader=crown_shader, model=leaves.build())
    crown.setTransparency(TransparencyAttrib.MNone)  # alpha means sway here, not opacity
    crown.set_shader_input("opacity", 1.0)
    return tree

"""What grows and lies under the trees: ferns, fallen leaves, mushrooms, mossy stones."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_rock
from client.world.plants import leaf_entity
from client.world.shapes import lathe

FERN_TINTS: tuple[RgbColor, ...] = ((0.33, 0.50, 0.17), (0.40, 0.54, 0.18), (0.28, 0.45, 0.19))
DRY_LEAVES: tuple[RgbColor, ...] = ((0.50, 0.34, 0.17), (0.42, 0.28, 0.15), (0.58, 0.44, 0.20), (0.36, 0.27, 0.17))
MOSS: RgbColor = (0.42, 0.50, 0.22)


def make_fern(parent: Entity, rng: random.Random) -> Entity:
    """Long leaves that rise from one place and bend down, each with small ones on both sides."""
    mesh, tint = MeshBuilder(), rng.choice(FERN_TINTS)
    fronds = rng.randint(8, 11)
    for i in range(fronds):
        angle = 2 * pi * i / fronds + rng.uniform(-0.25, 0.25)
        ahead, side = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle))
        reach, rise, steps = rng.uniform(0.45, 0.68), rng.uniform(0.75, 1.15), 13

        def spine(part: float) -> Vec3:
            return ahead * reach * part + Vec3(0, reach * rise * (1.75 * part - 1.45 * part * part), 0)

        for step in range(1, steps + 1):
            part = step / steps
            root, tip = spine(part - 0.5 / steps), spine(part + 0.5 / steps)
            size = 0.17 * reach / 0.55 * (1 - part) ** 0.75 * min(part * 4, 1) + 0.012
            shade = (0.55 + 0.55 * part) * rng.uniform(0.9, 1.1)
            leaf = color.rgba(*(value * shade for value in tint), 0.35 * part)
            normal = (Vec3(0, 1, 0) + ahead * (part - 0.4)).normalized()
            for way in (-1, 1):
                end = root + side * way * size + ahead * size * 0.45 - Vec3(0, size * 0.25, 0)
                mesh.add([root, tip, end], [normal] * 3, [leaf] * 3, [0, 1, 2])
    return leaf_entity(parent, mesh)


def add_dry_leaves(parent: Entity, rng: random.Random, places: list[Vec3]) -> None:
    mesh = MeshBuilder()
    for place in places:
        angle, size, tint = rng.uniform(0, 2 * pi), rng.uniform(0.035, 0.065), rng.choice(DRY_LEAVES)
        along = Vec3(cos(angle), rng.uniform(-0.15, 0.3), sin(angle)) * size
        across = Vec3(-sin(angle), rng.uniform(-0.2, 0.2), cos(angle)) * size * 0.5
        middle = place + Vec3(0, 0.022, 0)
        mesh.add(
            [middle - along, middle + across, middle + along, middle - across], [Vec3(0, 1, 0)] * 4,
            [color.rgba(*tint, 0)] * 4, [0, 1, 2, 0, 2, 3],
        )
    leaf_entity(parent, mesh).hide(SUN_VIEW)


def add_mushroom(mesh: MeshBuilder, place: Vec3, size: float, cap: RgbColor) -> None:
    """For the shader of leaves: the last number of a color says how it bends in the wind, so it is 0 here."""
    for profile, tint in (
        ([(0.022, 0), (0.017, 0.05), (0.019, 0.09)], (0.80, 0.74, 0.62)),
        ([(0.018, 0.075), (0.062, 0.072), (0.058, 0.095), (0.034, 0.118), (0, 0.126)], cap),
    ):
        shape = lathe([(radius * size, height * size) for radius, height in profile], 10)
        mesh.add(
            [place + v for v in shape.vertices], list(shape.normals), [color.rgba(*tint, 0)] * len(shape.vertices),
            list(shape.triangles),
        )


def add_mossy_rock(mesh: MeshBuilder, rng: random.Random, place: Vec3, size: float, sides: int = 14) -> None:
    """Moss grows on its upper side."""
    rock = MeshBuilder()
    add_rock(rock, rng, place, size, sides)
    colors = []
    for normal, tint in zip(rock.normals, rock.colors):
        moss = min(max(normal.y * 1.6 - 0.35 + rng.uniform(-0.12, 0.12), 0), 0.85)
        gray = (tint[0] * 0.72, tint[1] * 0.74, tint[2] * 0.72)
        colors.append(color.rgba(*(a + (b - a) * moss for a, b in zip(gray, MOSS)), 1))
    mesh.add(rock.vertices, rock.normals, colors, rock.triangles)

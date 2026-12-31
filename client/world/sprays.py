"""Whole twigs, bushes and flowers on small bent sheets. Their pictures are made in Blender, see tools/plant_pictures.py."""
import random
from math import cos, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Shader, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.shaders import spray_shader

PLANTS = (  # the same order as in tools/plant_pictures.py; the first one is in the lower left corner
    "oak", "oak_2", "fir", "fir_2", "olive", "olive_2", "cypress", "fern",
    "shrub", "oleander", "grass", "dry_grass", "daisies", "poppies", "lavender", "asphodel",
)
CELLS, EDGE = 4, 0.004  # pictures in a row, and what is cut off around each of them
UP = Vec3(0, 1, 0)
TOWARD, RIGHT = Vec3(0.7071, 0, -0.7071), Vec3(0.7071, 0, 0.7071)  # to the camera, which never turns
Tint = tuple[float, float, float]
PLAIN: Tint = (1.0, 1.0, 1.0)


def random_way(rng: random.Random) -> Vec3:
    return Vec3(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)).normalized()


def add_spray(
    mesh: MeshBuilder, root: Vec3, way: Vec3, look: Vec3, size: float, plant: str, tint: Tint = PLAIN, light: Vec3 | None = None,
    shade: tuple[float, float] = (0.55, 1.05), droop: float = 0.15, sway: tuple[float, float] = (0.2, 0.6), wide: float = 1.0, steps: int = 2,
) -> None:
    """One picture. It grows from the root along `way` and shows its upper side to `look`.

    light: where the whole crown looks at this place, so that it is lit as one round thing. shade: how bright it is
    at its root and at its end. droop: how much the end hangs down. sway: how much both of them move in the wind.
    """
    way = way.normalized()
    side = way.cross(look)
    side = side.normalized() if side.length() > 0.01 else RIGHT
    column, row = PLANTS.index(plant) % CELLS, PLANTS.index(plant) // CELLS
    vertices, colors, uvs, triangles = [], [], [], []
    for i in range(steps + 1):
        part = i / steps
        middle = root + way * size * part - UP * droop * size * part * part
        bright = shade[0] + (shade[1] - shade[0]) * part
        for across in (-1, 1):
            vertices.append(middle + side * across * size * 0.5 * wide)
            colors.append(color.rgba(*(value * bright * 0.5 for value in tint), sway[0] + (sway[1] - sway[0]) * part))
            uvs.append(((column + EDGE + (1 - 2 * EDGE) * (across + 1) / 2) / CELLS, (row + EDGE + (1 - 2 * EDGE) * part) / CELLS))
    for i in range(steps):
        a = i * 2
        triangles += [a, a + 1, a + 2, a + 1, a + 3, a + 2]
    mesh.add(vertices, [(light or look).normalized()] * len(vertices), colors, triangles, uvs)


def add_crown(
    mesh: MeshBuilder, rng: random.Random, center: Vec3, reach: Vec3, count: int, size: float, plants: tuple[str, ...], tint: Tint, inside: Vec3 | None = None,
) -> None:
    """A cloud of twigs that grow from its middle to all sides. inside: the middle of the whole tree, where it is dark."""
    for i in range(count):
        high = 1 - 1.75 * (i + 0.5) / count  # spread evenly, and few of them look down
        angle, flat = i * 2.39996 + rng.uniform(-0.3, 0.3), max(1 - high * high, 0) ** 0.5
        out = Vec3(cos(angle) * flat, high, sin(angle) * flat)
        root = center + Vec3(out.x * reach.x, out.y * reach.y, out.z * reach.z) * rng.uniform(0.10, 0.45)
        way = (out + random_way(rng) * 0.35 + UP * 0.12).normalized()
        look = (out * 0.8 + UP * 0.7 + random_way(rng) * 0.45).normalized()
        light = (out + UP * 0.25 + random_way(rng) * 0.25 + ((center - inside).normalized() * 0.6 if inside else Vec3(0, 0, 0))).normalized()
        warm = rng.uniform(0.86, 1.14)
        add_spray(
            mesh, root, way, look, size * rng.uniform(0.8, 1.15), rng.choice(plants), (tint[0] * warm * rng.uniform(0.94, 1.10), tint[1] * warm, tint[2] * warm),
            light, (0.42 + 0.12 * high, 1.0 + 0.10 * high),
        )


def add_tuft(mesh: MeshBuilder, rng: random.Random, foot: Vec3, size: float, plant: str, tint: Tint = PLAIN, sheets: int = 2) -> None:
    """Grass, flowers or a bush. The camera never turns, so its sheets stand across the way we look, one behind another."""
    for i in range(sheets):
        aside = rng.uniform(-0.18, 0.18) * size
        back = (i - (sheets - 1) / 2) * 0.28 * size
        lean = UP + TOWARD * rng.uniform(-0.10, 0.22) + RIGHT * rng.uniform(-0.12, 0.12)
        turn = rng.uniform(-0.45, 0.45)
        look = (TOWARD * cos(turn) + RIGHT * sin(turn)).normalized()
        warm = rng.uniform(0.88, 1.12)
        add_spray(
            mesh, foot + RIGHT * aside - TOWARD * back, lean, look, size * rng.uniform(0.85, 1.12), plant, tuple(value * warm for value in tint),
            (UP + TOWARD * 0.35).normalized(), (0.62, 1.08), 0.0, (0.0, 0.7), rng.choice((-1, 1)) * rng.uniform(0.9, 1.1),
        )


def spray_entity(parent: Entity | None, mesh: MeshBuilder, shader: Shader = spray_shader, has_shadow: bool = True) -> Entity:
    sprays = Entity(double_sided=True, shader=shader, model=mesh.build())
    if parent is not None:
        sprays.parent = parent
    sprays.setTransparency(TransparencyAttrib.MMultisample)  # soft edges, and no need to sort the leaves
    sprays.set_shader_input("opacity", 1.0)
    if not has_shadow:
        sprays.hide(SUN_VIEW)
    return sprays

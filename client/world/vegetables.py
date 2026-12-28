"""Single vegetables, and the basket for them. A vegetable stands at height 0, with its root below."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, color, scene

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_stick
from client.world.plants import leaf_entity
from client.world.shaders import wood_shader
from client.world.shapes import lathe
from shared.world import VegetableKind

RIPE_ROW = 0.86  # where in its tile a ripe vegetable grows: in reach of someone beside the bed
WICKER = (0.66, 0.50, 0.30)
BASKET_RADIUS, BASKET_HEIGHT = 0.30, 0.27


def add_leaf(
    leaves: MeshBuilder, points: list[Vec3], tint: RgbColor, sway: float, lean=Vec3(0, 0, 0)
) -> None:
    """A flat leaf that starts at the first point, which is darker and does not sway."""
    normal = (Vec3(0, 1, 0) + lean).normalized()
    colors = [color.rgba(*(part * 0.6 for part in tint), 0)] + [color.rgba(*tint, sway)] * (len(points) - 1)
    triangles = [index for i in range(1, len(points) - 1) for index in (0, i, i + 1)]
    leaves.add(points, [normal] * len(points), colors, triangles)


def add_cabbage(leaves: MeshBuilder, rng: random.Random, center: Vec3, size: float) -> None:
    """Rounded leaves in circles: the outer ones lie open, the inner ones close into a head."""
    for level, (count, open_by) in enumerate(((8, 1.0), (7, 0.7), (6, 0.42), (4, 0.18))):
        for i in range(count):
            angle = 2 * pi * (i + level * 0.4) / count + rng.uniform(-0.15, 0.15)
            out, side = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle))
            tip = center + out * size * (0.25 + 0.95 * open_by) + Vec3(0, size * (1.15 - 0.75 * open_by), 0)
            middle = center + out * size * (0.35 + 0.45 * open_by) + Vec3(0, size * (0.6 - 0.25 * open_by), 0)
            half = side * size * 0.52
            pale = 1 - open_by
            tint = (0.36 + 0.20 * pale, 0.52 + 0.16 * pale, 0.36 + 0.02 * pale)
            add_leaf(leaves, [center, middle + half, tip + half * 0.5, tip - half * 0.5, middle - half],
                     tint, 0.0, out * 0.5 * open_by)


def make_vegetable(kind: VegetableKind, rng: random.Random) -> Entity:
    mesh = MeshBuilder()
    match kind:
        case "cabbage":
            _add_root(mesh, [(0, -0.10), (0.02, -0.07), (0.03, 0.02)], (0.62, 0.60, 0.42), (0.62, 0.60, 0.42))
            add_cabbage(mesh, rng, Vec3(0, 0, 0), 0.19)
        case "onion":
            _add_root(
                mesh, [(0, -0.10), (0.035, -0.085), (0.06, -0.04), (0.045, 0.005), (0.018, 0.04), (0.014, 0.07)],
                (0.80, 0.50, 0.20), (0.82, 0.76, 0.50),
            )
            _add_tops(mesh, rng, 14, (0.40, 0.60, 0.26), length=(0.28, 0.42), width=0.013, spread=0.28)
        case "turnip":
            _add_root(
                mesh, [(0, -0.20), (0.010, -0.14), (0.05, -0.10), (0.078, -0.045), (0.06, 0.005), (0.02, 0.025)],
                (0.92, 0.88, 0.80), (0.50, 0.24, 0.36),
            )
            _add_tops(mesh, rng, 12, (0.32, 0.52, 0.20), length=(0.24, 0.34), width=0.045, spread=0.42)
    return leaf_entity(scene, mesh)


def _add_root(mesh: MeshBuilder, outline: list[tuple[float, float]], low: RgbColor, high: RgbColor) -> None:
    """The round part that sits in the soil. Its color changes from the bottom to the top."""
    root = lathe(outline, 14)
    bottom, height = outline[0][1], outline[-1][1] - outline[0][1]
    colors = []
    for vertex in root.vertices:
        part = min(1, ((vertex.y - bottom) / height) ** 2 * 1.4)
        colors.append(color.rgba(*(a + (b - a) * part for a, b in zip(low, high)), 0))
    mesh.add(list(root.vertices), list(root.normals), colors, list(root.triangles))


def _add_tops(
    mesh: MeshBuilder, rng: random.Random, count: int, tint: RgbColor,
    length: tuple[float, float], width: float, spread: float,
) -> None:
    """Long leaves that rise from one place and bend outward."""
    for i in range(count):
        angle = 2 * pi * i / count + rng.uniform(-0.3, 0.3)
        out, side = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle)) * width
        tall, lean = rng.uniform(*length), spread * rng.uniform(0.3, 1.0)
        middle = out * tall * lean * 0.4 + Vec3(0, tall * 0.62, 0)
        tip = out * tall * lean * 1.2 + Vec3(0, tall, 0)
        shade = rng.uniform(0.85, 1.15)
        add_leaf(mesh, [Vec3(0, 0, 0), middle + side, tip, middle - side],
                 tuple(part * shade for part in tint), 0.15, out * 0.6)


def weave(mesh: MeshBuilder, radius: float, tall: float, longer: float = 1.0) -> None:
    """The body of a basket from thin branches, wider at the top. longer: how much it is stretched along z."""
    stakes, rounds, steps = 14, 9, 42

    def radius_at(height: float) -> float:
        return radius * (0.72 + 0.28 * height / tall)

    bottom = lathe([(radius * 0.74, 0.015), (0, 0.02)], 20)
    dark = color.rgba(*(part * 0.55 for part in WICKER), 1)
    mesh.add([Vec3(v.x, v.y, v.z * longer) for v in bottom.vertices], [Vec3(0, 1, 0)] * len(bottom.vertices),
             [dark] * len(bottom.vertices), list(bottom.triangles))
    for level in range(rounds):
        height = 0.02 + (tall - 0.02) * level / (rounds - 1)
        is_rim = level == rounds - 1
        points = []
        for i in range(steps + 1):
            angle = 2 * pi * i / steps
            weave = 0 if is_rim else 0.010 * cos(angle * stakes / 2 + pi * level)
            r = radius_at(height) + weave
            points.append(Vec3(cos(angle) * r, height, sin(angle) * r * longer))
        thickness = 0.024 if is_rim else 0.017
        # A stick is made for points in a line, so a circle is put together from short ones.
        for start, end in zip(points, points[1:]):
            add_stick(mesh, [start, end], [thickness] * 2, tuple(p * (0.9 + 0.2 * (level % 2)) for p in WICKER), 5)
    for i in range(stakes):
        angle = 2 * pi * (i + 0.5) / stakes
        out = Vec3(cos(angle), 0, sin(angle) * longer)
        add_stick(mesh, [out * radius_at(0), out * radius_at(tall) + Vec3(0, tall, 0)], [0.013, 0.013], WICKER, 5)


def make_basket() -> Entity:
    """With a handle over it."""
    mesh = MeshBuilder()
    weave(mesh, BASKET_RADIUS, BASKET_HEIGHT)
    handle = [
        Vec3(cos(pi * i / 14) * BASKET_RADIUS, BASKET_HEIGHT + sin(pi * i / 14) * 0.30, 0) for i in range(15)
    ]
    for start, end in zip(handle, handle[1:]):
        add_stick(mesh, [start, end], [0.017] * 2, WICKER, 6)
    basket = Entity(model=mesh.build(), shader=wood_shader, double_sided=True)
    basket.set_shader_input("grain_size", 0.25)
    return basket

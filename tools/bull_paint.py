"""Paints the bull like the ones on the walls of Knossos: cream with big brown patches. Used by convert_bull.py inside Blender."""
import bpy
import numpy as np

from animal_bones import choose
from bull_body import EYE, EYE_SIZE, HORN, SIZE, curve
from scars import bake_places, soft

PICTURE = 2048  # pixels
CREAM, BROWN, DARK = np.array((0.74, 0.65, 0.52)), np.array((0.27, 0.155, 0.10)), np.array((0.085, 0.055, 0.045))
HOOF, NOSE = np.array((0.16, 0.13, 0.11)), np.array((0.15, 0.11, 0.105))
HORN_PALE, HORN_TIP = np.array((0.80, 0.70, 0.52)), np.array((0.13, 0.10, 0.08))
# Side (0 = both), and in the sizes of the downloaded model: middle (y, z), half of its length and height.
PATCHES = (
    (1, -2.3, 5.7, 1.45, 1.55), (0, 1.0, 7.5, 1.05, 1.25), (0, 4.4, 6.5, 1.25, 1.75), (1, 1.6, 4.4, 0.75, 0.60), (1, 3.4, 3.4, 0.70, 0.75),
    (-1, -3.7, 6.2, 1.10, 1.70), (-1, -0.9, 4.6, 1.05, 0.90), (-1, 1.5, 5.9, 0.95, 1.30), (-1, 3.6, 3.7, 0.95, 0.90),
    (1, -5.7, 6.9, 0.85, 1.05), (-1, -5.4, 7.2, 0.70, 0.80),
)


def noise(places: np.ndarray, seed: int) -> np.ndarray:
    """Soft random spots, from -1 to 1. One spot is as big as 1."""
    corner = np.floor(places).astype(np.int64)
    part = places - corner
    part = part * part * (3 - 2 * part)
    result = np.zeros(len(places))
    for i in range(8):
        step = np.array((i & 1, i >> 1 & 1, i >> 2 & 1))
        x, y, z = (corner + step).T
        mixed = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
        mixed = ((mixed ^ (mixed >> 13)) * 1274126177) & 0xFFFFFFFF
        value = ((mixed ^ (mixed >> 16)) & 0xFFFF) / 32767.5 - 1
        result += value * np.prod(np.where(step, part, 1 - part), axis=1)
    return result


def _mix(color: np.ndarray, other: np.ndarray, share: np.ndarray) -> np.ndarray:
    share = np.asarray(share)[:, None]
    return color * (1 - share) + other * share


def _colors(places: np.ndarray) -> np.ndarray:
    """places: in the sizes of the downloaded model."""
    x, y, z = places.T
    # Hair lies along the body, on the legs it hangs down.
    along = noise(places * (26, 5, 26), 1) * 0.6 + noise(places * (60, 11, 60), 2) * 0.4
    hanging = noise(places * (26, 26, 5), 3) * 0.6 + noise(places * (60, 60, 11), 4) * 0.4
    hair = np.where(z > 3.2, along, hanging)
    cloudy = noise(places * 0.9, 5)

    color = CREAM * (1 + 0.05 * cloudy + 0.09 * hair)[:, None]
    color = _mix(color, CREAM * (0.86, 0.78, 0.68), 0.55 * soft((4.2 - z) / 2.2))  # lower parts are darker
    uneven = 0.34 * noise(places * 0.95, 6) + 0.17 * noise(places * 2.3, 7) + 0.05 * hair
    inside = np.full(len(places), -9.0)
    for side, py, pz, long, high in PATCHES:
        depth = 1 - np.hypot((y - py) / long, (z - pz) / high)
        if side:
            depth -= 1.6 * soft((0.25 - x * side) / 0.5)  # it ends near the middle of the back
        inside = np.maximum(inside, depth)
    brown = BROWN * (1 + 0.16 * cloudy + 0.22 * hair)[:, None]
    color = _mix(color, brown, soft((inside + uneven) / 0.09 + 0.5))

    # The neck and shoulders of a bull are darker than the rest.
    color = color * (1 - 0.30 * soft((-0.8 - y) / 2.2) * soft((y + 6.0) / 1.2) * soft((7.9 - z) / 2.0))[:, None]
    # Knees and the skin above the hooves are darker, the end of the tail nearly black.
    color = _mix(color, brown * 0.8, 0.75 * soft((1.05 - z + 0.12 * hair) / 0.45) * (z > 0.45))
    tail = (y > 4.55) & (abs(x) < 0.65) & (z < 3.4)
    color = _mix(color, DARK * (1 + 0.5 * hair)[:, None], tail * soft((3.2 - z + 0.25 * hair) / 0.5))
    # Curls between the horns.
    curls = noise(places * 9 + noise(places * 5, 12)[:, None] * 0.9, 8) + 0.5 * noise(places * 21, 13)
    top = soft((-5.0 - y) / 0.4) * soft((z - 7.25) / 0.5) * (abs(x) < 1.1)
    color = color * (1 - top * np.clip(0.22 - 0.30 * curls, 0, 0.45))[:, None]

    # The nose, wet and dark, with a light ring around it like wild cattle have.
    nose = -y - 0.55 * (z - 5.6) - 6.72 + 0.03 * hair
    color = _mix(color, CREAM * 1.08, 0.8 * soft((nose + 0.42) / 0.16) * (z < 6.6))
    color = _mix(color, NOSE * (1 + 0.2 * noise(places * 22, 9))[:, None], soft((nose + 0.10) / 0.10))
    nostril = np.hypot((abs(x) - 0.44) / 0.17, (z - 5.98 - 0.35 * (abs(x) - 0.44)) / 0.10)
    color = _mix(color, DARK * 0.25, (y < -6.5) * (1 - soft((nostril - 0.75) / 0.4)))
    mouth = abs(z - 5.36 - 0.10 * (y + 7))
    color = _mix(color, DARK * 0.4, (y < -6.0) * soft((-6.0 - y) / 0.2) * (1 - soft((mouth - 0.02) / 0.05)))

    ear = (abs(x) > 1.25) & (y < -4.9) & (z < 7.62) & (z > 6.4)
    color = _mix(color, np.array((0.45, 0.28, 0.21)) * (1 + 0.3 * hair)[:, None], ear * (0.65 * (y < -5.55)))
    color = _mix(color, DARK * 1.6, ear * soft((abs(x) - 1.95) / 0.35))

    line = np.array([curve(HORN, i / 60) for i in range(61)])
    far, place = np.full(len(x), 9.0), np.zeros(len(x))
    side_places = np.abs(places * (1, 0, 0)) + places * (0, 1, 1)
    for i, point in enumerate(line):
        now = np.linalg.norm(side_places - point, axis=1)
        place = np.where(now < far, i / 60, place)
        far = np.minimum(far, now)
    horn = _mix(np.tile(HORN_PALE, (len(x), 1)), HORN_TIP, soft((place - 0.70) / 0.28))
    horn = _mix(horn, HORN_PALE * 0.60, 0.7 * soft((0.22 - place) / 0.2)) * (1 + 0.10 * noise(places * (30, 30, 8), 10))[:, None]
    color = _mix(color, horn, (far < np.interp(place, (0, 1), (0.31, 0.10))) & (abs(x) > 1.08))

    split = (abs(abs(x) - 1.0) < 0.028) & (y < np.where(y > 1, 4.35, -2.1))
    hoof = _mix(HOOF * (1 + 0.25 * noise(places * (9, 9, 26), 11))[:, None], DARK * 0.3, split)
    return _mix(color, hoof, soft((0.47 - z) / 0.05))


def _paint_eyes(color: np.ndarray, places: np.ndarray, body) -> np.ndarray:
    """places: in tiles. The lid is dark skin, the eye itself is nearly black and has a small light."""
    for side in (1, -1):
        middle = np.array(body[f"eye_{'left' if side > 0 else 'right'}"])
        look = np.array(body["look"]) * (side, 1, 1)
        away = places - middle
        far, out = np.linalg.norm(away, axis=1) / (EYE_SIZE * SIZE), away @ look / (EYE_SIZE * SIZE)
        color = _mix(color, DARK * 1.3, 0.9 * (1 - soft((far - 1.55) / 0.5)))
        ball = abs(far - 1.0) < 0.05
        color = _mix(color, np.array((0.10, 0.045, 0.02)), ball)
        color = _mix(color, np.array((0.006, 0.005, 0.005)), ball * soft((out - 0.72) / 0.08))
        shine = np.linalg.norm(away / (EYE_SIZE * SIZE) - look * 0.86 - (0, -0.22, 0.42), axis=1)
        color = _mix(color, np.array((0.95, 0.95, 0.92)), ball * (1 - soft((shine - 0.12) / 0.06)))
    return color


def _bake_shade() -> np.ndarray:
    """How open every place is: darker in the folds of the skin, under the ears and between the legs."""
    material = bpy.context.object.data.materials[0]
    picture = bpy.data.images.new("shade", PICTURE, PICTURE, is_data=True)
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = picture
    material.node_tree.nodes.active = node
    bpy.context.scene.cycles.samples = 48
    bpy.context.scene.world = bpy.context.scene.world or bpy.data.worlds.new("world")
    bpy.context.scene.world.light_settings.distance = 0.35  # tiles
    bpy.ops.object.bake(type="AO", margin=6)
    shade = np.array(picture.pixels[:], dtype=np.float32).reshape(-1, 4)[:, 0]
    material.node_tree.nodes.remove(node)
    bpy.data.images.remove(picture)
    return shade


def paint(body) -> None:
    choose(body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")
    material = bpy.data.materials.new("hide")
    material.use_nodes = True
    body.data.materials.clear()
    body.data.materials.append(material)
    for polygon in body.data.polygons:
        polygon.material_index = 0
    bpy.context.scene.render.engine = "CYCLES"
    places = bake_places(body, PICTURE)
    color = _colors(places / SIZE) * (0.45 + 0.55 * _bake_shade())[:, None]
    color = _paint_eyes(color, places, body)

    picture = bpy.data.images.new("hide", PICTURE, PICTURE)
    pixels = np.ones((PICTURE * PICTURE, 4), dtype=np.float32)
    pixels[:, :3] = np.clip(color, 0, 1)
    picture.pixels = pixels.ravel()
    picture.file_format = "PNG"
    picture.pack()
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = picture
    shader = material.node_tree.nodes["Principled BSDF"]
    material.node_tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = 0.8

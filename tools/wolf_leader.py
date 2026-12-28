"""Turns the usual wolf into old Lycaon: heavy shoulders, a mane, grey fur, scars, a torn ear and the eyes of a man.

Used by convert_wolf.py inside Blender, after wolf_body.py. The wolf faces -Y, X is to its left and Z is up, in meters.
"""
import random

import numpy as np
from mathutils import Vector

from scars import bake_places, distance_to, paint_scar, scar_line, soft
from wolf_body import PICTURE

EAR, EAR_TIP = Vector((-0.06, -0.47, 0.93)), Vector((-0.12, -0.47, 1.06))  # the right one
EAR_LEFT_WHOLE = 0.55
MANE = 0.55  # how much longer its hair is; 1 = twice as long
FACE_ENDS = -0.42  # y; the hair of the face stays short
FACE_SCAR, BODY_SCAR = 0.0036, 0.0070  # half of the width
SCARS = (  # side, points and width
    (1, ((-0.52, 0.955), (-0.565, 0.90), (-0.60, 0.845)), FACE_SCAR),  # over the left eye
    (1, ((-0.27, 0.80), (-0.19, 0.67), (-0.17, 0.52)), BODY_SCAR),
    (1, ((-0.20, 0.80), (-0.12, 0.68), (-0.10, 0.55)), BODY_SCAR),
    (1, ((0.34, 0.74), (0.42, 0.62), (0.43, 0.50)), BODY_SCAR),
    (-1, ((-0.645, 0.865), (-0.615, 0.82), (-0.60, 0.78)), FACE_SCAR),
    (-1, ((0.02, 0.76), (0.12, 0.66), (0.14, 0.55)), BODY_SCAR),
    (-1, ((0.10, 0.77), (0.20, 0.68), (0.22, 0.58)), BODY_SCAR),
)
BALD = 1.9  # no hair is so near to a scar, in its widths
SCAR_COLOR, SCAR_EDGE = (0.56, 0.43, 0.40), (0.20, 0.17, 0.16)

EYES = (Vector((0.051, -0.549, 0.900)), Vector((-0.052, -0.556, 0.900)))
EYE_FROM, EYE_TO = 0.0110, 0.0146  # how far its skin is from the middle: it is a ball with corners
PUPIL, IRIS = 0.16, 0.38  # radians from the middle of the look; a wolf has no white around it, but a man has
IRIS_COLOR, IRIS_EDGE, WHITE = (0.30, 0.42, 0.52), (0.08, 0.12, 0.17), (0.80, 0.76, 0.72)
EYELID = (0.06, 0.05, 0.05)


def _mane(places: np.ndarray) -> np.ndarray:
    """1 on the neck, the shoulders and the chest, 0 on the rest of the body."""
    y, z = places[:, 1], places[:, 2]
    return soft((y - FACE_ENDS) / 0.08) * soft((0.10 - y) / 0.22) * soft((z - 0.50) / 0.16)


def one_tuft_of(root: Vector) -> int:
    """The mane is the thickest."""
    return 2 if _mane(np.array([root]))[0] > 0.3 else 4


def _places(mesh) -> np.ndarray:
    values = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", values)
    return values.reshape(-1, 3)


def _swell(places: np.ndarray) -> np.ndarray:
    """Higher and wider shoulders, and a thicker neck."""
    x, y, z = places.T
    front = np.exp(-((y + 0.17) / 0.20) ** 2)
    x = x * (1 + 0.24 * front * soft((z - 0.30) / 0.25))
    z = z + 0.050 * front * soft((z - 0.50) / 0.30)
    return np.stack((x, y, z), axis=1)


def _part_of_ear(places: np.ndarray) -> np.ndarray:
    """0 at the root of the torn ear and 1 at its tip; less than 0 everywhere else."""
    way = np.array(EAR_TIP - EAR)
    part = (places - np.array(EAR)) @ way / (way @ way)
    aside = np.linalg.norm(places - np.array(EAR) - part[:, None] * way, axis=1)
    return np.where((aside < 0.07) & (places[:, 0] < -0.035), part, -1)


def grow(body, hair) -> None:
    rng = random.Random(9)
    skin = _places(body.data)
    ear = _part_of_ear(skin)
    torn = ear > EAR_LEFT_WHOLE
    uneven = 0.10 * np.sin(skin[:, 1] * 190)
    skin -= np.where(torn, (ear - EAR_LEFT_WHOLE) * 0.9 + uneven * (ear - EAR_LEFT_WHOLE), 0)[:, None] * np.array(EAR_TIP - EAR)
    body.data.vertices.foreach_set("co", _swell(skin).ravel())
    body.data.update()

    # Four points in a row are one tuft: two at the root and two at the tip.
    points = _places(hair.data).reshape(-1, 4, 3)
    roots = points[:, :2].mean(axis=1)
    is_lost = _part_of_ear(roots) > EAR_LEFT_WHOLE - 0.08
    longer = 1 + MANE * _mane(roots) * np.array([rng.uniform(0.6, 1.2) for _ in roots])
    longer += np.array([rng.uniform(-0.1, 0.25) for _ in roots]) * (roots[:, 1] > FACE_ENDS)  # old fur is ragged
    moved = _swell(points.reshape(-1, 3)).reshape(-1, 4, 3)
    new_roots = moved[:, :2].mean(axis=1)
    along = moved[:, 2:].mean(axis=1) - new_roots  # only longer: a wide tuft looks like a board
    moved[:, 2:] += (along * (longer - 1)[:, None])[:, None]
    moved[:, 2:, 2] -= 0.018 * _mane(roots)[:, None]  # long hair is heavy
    tips = moved[:, 2:].mean(axis=1)
    half_width = np.linalg.norm(moved[:, 2] - moved[:, 3], axis=1) / 2
    for scar in SCARS:
        line = scar_line(body, *scar)
        reach = BALD * scar[2] + 0.7 * half_width
        for part in (0, 0.25, 0.5, 0.75, 1):  # long hair from above must not cover it either
            is_lost |= distance_to(line, new_roots + (tips - new_roots) * part)[:, 0] < reach
    moved[is_lost] = new_roots[is_lost, None]
    hair.data.vertices.foreach_set("co", moved.astype(np.float32).ravel())
    hair.data.update()


def _grey(color: np.ndarray, places: np.ndarray, darkest: float, lightest: float) -> np.ndarray:
    """The dark back stays a little darker, but the face becomes almost white."""
    light = color.mean(axis=1, keepdims=True)
    grey = darkest + (lightest - darkest) * np.clip(light, 0, 1) ** 1.15
    y, z = places[:, 1:2], places[:, 2:3]
    white = soft((-0.44 - y) / 0.12) * 0.45 * soft((z - 0.70) / 0.05)
    grey = grey + (lightest * 0.92 - grey) * white
    return grey * np.array((0.97, 0.99, 1.0)) + (color - light) * 0.12


def age(body, hair) -> None:
    """Grey fur, scars and human eyes."""
    picture = next(n for n in body.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE").image
    places = bake_places(body, PICTURE)
    pixels = np.array(picture.pixels[:], dtype=np.float32).reshape(-1, 4)
    old = pixels[:, :3].copy()
    light = old.mean(axis=1, keepdims=True)
    is_flesh = soft((old[:, :1] - old[:, 1:2] * 1.45) / 0.08)  # the mouth and the tongue
    is_nose = soft((-0.685 - places[:, 1:2]) / 0.012) * soft((places[:, 2:3] - 0.77) / 0.01)
    keeps = np.maximum(is_flesh, is_nose)
    fur = _grey(old, places, 0.09, 0.90) * (1 - keeps) + old * keeps
    for scar in SCARS:
        fur = paint_scar(fur, light, distance_to(scar_line(body, *scar), places), scar[2], SCAR_COLOR, SCAR_EDGE)
    for eye in EYES:
        fur = _paint_eye(fur, old, places, eye)
    pixels[:, :3] = np.clip(fur, 0, 1)
    picture.pixels = pixels.ravel()
    picture.pack()

    paint = hair.data.color_attributes["Color"]
    colors = np.empty(len(paint.data) * 4, dtype=np.float32)
    paint.data.foreach_get("color_srgb", colors)
    colors = colors.reshape(-1, 4)
    corners = np.empty(len(hair.data.loops), dtype=np.int32)
    hair.data.loops.foreach_get("vertex_index", corners)
    colors[:, :3] = np.clip(_grey(colors[:, :3], _places(hair.data)[corners], 0.13, 1.0), 0, 1)
    paint.data.foreach_set("color_srgb", colors.ravel())


def _paint_eye(fur: np.ndarray, old: np.ndarray, places: np.ndarray, eye: Vector) -> np.ndarray:
    from_middle = places - np.array(eye)
    far = np.linalg.norm(from_middle, axis=1)
    on_eye = (far > EYE_FROM) & (far < EYE_TO)
    ways = from_middle / np.maximum(far, 1e-6)[:, None]
    front = on_eye & (ways[:, 1] < -0.2)
    amber = ways[front & (old[:, 0] > 0.35) & (old[:, 0] > old[:, 2] * 2)]  # the eye of a wolf
    look = amber.mean(axis=0) / np.linalg.norm(amber.mean(axis=0))
    angle = np.arccos(np.clip(ways @ look, -1, 1))[:, None]
    color = np.where(angle < PUPIL, 0.01, np.array(WHITE))
    ring = soft((angle - PUPIL) / 0.03) * (1 - soft((angle - IRIS) / 0.05))
    near_edge = soft((angle - IRIS + 0.12) / 0.10)
    color = color * (1 - ring) + (np.array(IRIS_COLOR) * (1 - near_edge) + np.array(IRIS_EDGE) * near_edge) * ring
    eyelid = 1 - soft((far - EYE_TO - 0.002) / 0.009)[:, None]  # dark, so the light eyes are seen from far away
    fur = fur * (1 - 0.85 * eyelid) + np.array(EYELID) * 0.85 * eyelid
    return np.where(on_eye[:, None], color, fur)

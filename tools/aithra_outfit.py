"""Aithra's clothes: a long dress, and a veil that lies on her hair and falls down her back.

Used by convert_heroine.py, runs inside Blender. The body, the face and the hair are made in heroine_outfit.py.
"""
from math import cos, pi, radians, sin

from hero_outfit import VEIL, Part, body_radius, smooth
from heroine_outfit import Head, dress_woman, make_loose_hair
from mathutils import Vector

HEM = 0.075  # just above the ground
HAIR_END = 1.17
VEIL_END = 0.78  # below the hips
COLUMNS, DOME_ROWS, FALL_ROWS = 61, 20, 44
FRONT_EDGE = 72  # degrees above straight ahead: the hair over the forehead stays free
OVER_HAIR = 0.030  # tiles from the skin of the head
BESIDE = 84, 60, 56  # degrees from the middle to the side edges: over the ears, behind them, below the shoulders


def make_veil(woman):
    part, head = Part("veil"), Head(woman)
    middle = head.middle

    def add(place, u, from_ends, weights, fold=0.0):
        """u goes from the right edge (-1) to the left one (1). from_ends: tiles to the front or the lower edge."""
        from_edge = min((1 - abs(u)) * 0.17, from_ends)
        part.add(place, (min(0.5 + from_edge * 3.2, 1), 0.85 + fold, VEIL, 0), weights)

    sides = [2 * column / (COLUMNS - 1) - 1 for column in range(COLUMNS)]
    for row in range(DOME_ROWS):  # over the head, from the forehead to its back
        t = row / (DOME_ROWS - 1)
        tilt = radians(FRONT_EDGE + (180 - FRONT_EDGE) * t)
        for u in sides:
            aside = radians(BESIDE[0] + (BESIDE[1] - BESIDE[0]) * smooth(0.1, 0.9, t)) * u
            way = Vector((sin(aside), -cos(aside) * cos(tilt), cos(aside) * sin(tilt)))
            away = OVER_HAIR + 0.006 * smooth(0.4, 1, t)
            add(head.surface(way, away), u, t * 0.18, {"Head": 1})

    reach = [((p - middle).x ** 2 + (p - middle).y ** 2) ** 0.5 for p in part.vertices[-COLUMNS:]]
    chin = woman.eye.z - 0.075
    for row in range(1, FALL_ROWS + 1):
        t = row / FALL_ROWS
        z = middle.z + (VEIL_END - middle.z) * t
        beside = BESIDE[1] + (BESIDE[2] - BESIDE[1]) * smooth(1.46, 1.25, z)
        # It bends like the hair under it, see lies_on_back in heroine_outfit.py.
        on_head, on_hips = smooth(chin - 0.8 * (chin - HAIR_END), chin, z), smooth(1.20, 0.95, z)
        weights = {"Head": on_head, "Spine2": (1 - on_head) * (1 - on_hips), "Hips": (1 - on_head) * on_hips}
        for column, u in enumerate(sides):
            aside = radians(beside) * u
            around = pi / 2 - aside
            near = max(body_radius(woman.trunk_tree, middle.y, z, around + k * 0.05) for k in range(-3, 4))
            # Over the hair on the back. Lower down the cloth hangs and does not follow the waist.
            wanted = near + 0.030 + 0.030 * smooth(1.15, 1.25, z) + 0.050 * smooth(1.32, 0.88, z)  # over the folds
            reach[column] = max(wanted, reach[column] - (0.0004 if z < 1.30 else 0.008))
            fold = sin(u * 15 + 0.8 * sin(u * 4)) * smooth(0.12, 0.7, t)
            r = reach[column] + 0.011 * fold
            add(Vector((sin(aside) * r, middle.y + cos(aside) * r, z)), u, (1 - t) * 0.8, weights, 0.15 * fold)
    for row in range(DOME_ROWS + FALL_ROWS - 1):
        for column in range(COLUMNS - 1):
            a = row * COLUMNS + column
            part.faces.append((a, a + 1, a + COLUMNS + 1, a + COLUMNS))
    return part


def dress_aithra(human, armature):
    return dress_woman(
        human, armature, lambda woman: [make_loose_hair(woman, end=HAIR_END, in_front=0.20), make_veil(woman)], HEM,
        loose=0.45, hips_at=0.22, flare=0.075,
    )

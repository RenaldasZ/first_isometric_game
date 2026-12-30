"""Amphitrite, the queen of the sea: a thin white chiton, a sea-green himation, pearls, and a crown with the claws of a crab.

Roman mosaics give her claws over the forehead and a net on her hair, see docs/zinios.md.

Used by convert_heroine.py, runs inside Blender. x = to her left, y = backward, z = up, in map tiles.
"""
import random
from math import cos, pi, sin

from drapery import add_roll, make_sash, make_wrap, tree_of
from heracles_outfit import bent_line
from hero_outfit import CAPE, CLOTH, Part, smooth
from heroine_outfit import EYES, WAIST, Head, Woman, make_body, make_face, make_loose_hair, make_top, soften_face
from jewels import add_ball, add_band, add_cord, around_limb, necklace
from mathutils import Vector

HEM = 0.050
BAND = 0.080  # how high over the middle of the head the crown is
PEARL = {"material": EYES, "tone": 0.0}  # white and wet, like the white of an eye
ONLY_HEAD = {"Head": 1}
rng = random.Random(29)


class OverClothes:
    """The hair in front lies over the himation, but it moves with the bones of the skin under it."""

    def __init__(self, skin, clothes):
        self.find_nearest, self.ray_cast = skin.find_nearest, clothes.ray_cast


def inside_chiton(p):
    """Pinned on the shoulders, with a soft neckline."""
    x = abs(p.x)
    neckline = 1.295 + 0.150 * smooth(0.030, 0.095, x) if p.y < 0.03 else 1.36 + 0.09 * smooth(0.03, 0.09, x)
    armhole = 0.150 + 0.20 * (1.33 - p.z) if p.z > 1.20 else 0.176 + 0.1 * (1.20 - p.z)
    return min(neckline - p.z, armhole - x, p.z - WAIST + 0.04)


def make_chiton_skirt(tree, center_y):
    """Thin cloth with many small folds, down to the feet."""
    return make_wrap(tree, center_y, WAIST, lambda a: HEM + 0.008 * sin(a * 2), CLOTH, flare=0.075, folds=34)


def add_claw(part, root, side):
    """A crab's claw: an arm, a thick hand and two fingers that almost meet."""
    lean = 0.42  # radians, away from the middle

    def at(x, z, y=0.0):
        x, z = 1.15 * (x * cos(lean) + z * sin(lean)), 1.15 * (z * cos(lean) - x * sin(lean))
        return root + Vector((side * x, y + 0.2 * z, z))

    arm = bent_line([at(0, -0.004), at(0.007, 0.008, -0.002), at(0.010, 0.020, -0.002)], 5)
    add_cord(part, arm, 0.0036, ONLY_HEAD, sides=8)
    add_ball(part, at(0.010, 0.027, -0.002), Vector((0.0082, 0.0058, 0.0105)), ONLY_HEAD, sides=12)
    for line, thick in (
        ((at(0.0140, 0.030), at(0.0185, 0.041), at(0.0165, 0.053), at(0.0095, 0.061)), 0.0044),
        ((at(0.0060, 0.032), at(0.0040, 0.041), at(0.0045, 0.049), at(0.0085, 0.055)), 0.0032),
    ):
        path = bent_line(line, 6)
        add_cord(part, path, lambda k, n=len(path), thick=thick: thick * (1 - 0.85 * smooth(0.35 * n, n - 1, k)) + 0.0004, ONLY_HEAD, sides=8)


def make_sea_crown(head):
    """A low golden band like running waves, a row of pearls, and the two claws."""
    part = Part("crown")

    def low(a):
        return BAND - 0.003 * (1 - cos(a))

    def waves(a):
        front = smooth(2.2, 0.2, min(a, 2 * pi - a))
        rise = (a * 13 / (2 * pi)) % 1  # each wave climbs slowly and falls at once
        return low(a) + 0.008 + (0.004 + 0.008 * front) * rise ** 1.6

    add_band(part, head, 0.030, low, waves, 0.026, points=208)
    for k in range(-9, 10):
        a = k * 0.155
        way = Vector((sin(a) * 0.10, -cos(a) * 0.10, low(a) - 0.030 * (1 - cos(a)) / 2 - 0.001))
        size = 0.0046 if k else 0.0075
        add_ball(part, head.surface(way, 0.029), size, ONLY_HEAD, sides=10, **PEARL)
    for side in (1, -1):
        root = head.surface(Vector((side * 0.038, -0.0925, BAND)), 0.027)
        add_claw(part, root + Vector((0, 0, 0.006)), side)
    return part


def make_hair_net(head):
    """Golden threads over the back of her head, with a pearl at every knot."""
    part, rows, columns = Part("net"), 6, 14

    def knot(row, column):
        down = 0.42 + 0.215 * row  # radians from the top of the head
        aside = (column + 0.5 * (row % 2) - columns / 2) / columns * 3.7
        back = Vector((sin(aside) * sin(down), cos(aside) * sin(down), cos(down)))
        return head.surface(back, 0.027)

    for row in range(rows):
        for column in range(columns + 1 - row % 2):
            here = knot(row, column)
            add_ball(part, here, 0.0036, ONLY_HEAD, sides=8, **PEARL)
            if row + 1 < rows:
                for step in (0, 1) if row % 2 else (-1, 0):
                    if 0 <= column + step <= columns - (row + 1) % 2:
                        there = knot(row + 1, column + step)
                        middle = (here + there) / 2
                        middle = head.surface(middle - head.middle, 0.026)
                        add_cord(part, bent_line([here, middle, there], 3), 0.0011, ONLY_HEAD, sides=5)
    return part


def make_pearls(woman, joints, head):
    part = Part("jewels")
    for wide, top, low, size, points in ((0.066, 1.415, 1.360, 0.0044, 41), (0.086, 1.405, 1.318, 0.0056, 41)):
        line = necklace(woman, wide, top, low, 0.007, points)
        for p in line:
            add_ball(part, p, size, woman.bones_near(p), **PEARL)
    drop = necklace(woman, 0.086, 1.405, 1.318, 0.009, 41)[20]
    add_ball(part, drop + Vector((0, 0, -0.016)), Vector((0.0070, 0.0065, 0.0095)), woman.bones_near(drop), sides=12, **PEARL)
    for side in ("Left", "Right"):
        shoulder, elbow, wrist = joints[f"{side}Arm"], joints[f"{side}ForeArm"], joints[f"{side}Hand"]
        add_cord(part, around_limb(woman.skin_tree, elbow, wrist, 0.90, 0.003), 0.0046, {f"{side}ForeArm": 1}, is_round=True)
        for p in around_limb(woman.skin_tree, elbow, wrist, 0.84, 0.004, points=20):
            add_ball(part, p, 0.0040, {f"{side}ForeArm": 1}, **PEARL)
        upper = around_limb(woman.skin_tree, shoulder, elbow, 0.62, 0.003, points=40)  # a snake of gold around the upper arm
        along = (elbow - shoulder).normalized()
        add_cord(part, [p + along * (0.030 * k / 40 - 0.015) for k, p in enumerate(upper)], 0.0042, {f"{side}Arm": 1})
        add_cord(part, [p + along * (0.030 * k / 40 + 0.015) for k, p in enumerate(upper)], 0.0034, {f"{side}Arm": 1})
    for side in (1, -1):  # pearls on the pins of the chiton
        spot = woman.trunk_tree.ray_cast(Vector((side * 0.112, -0.012, 1.6)), Vector((0, 0, -1)))[0]
        if spot:
            add_ball(part, spot + Vector((0, -0.004, 0.012)), Vector((0.0110, 0.0110, 0.0060)), woman.bones_near(spot), sides=12)
            add_ball(part, spot + Vector((0, -0.005, 0.019)), 0.0060, woman.bones_near(spot), **PEARL)
    return part


def dress_amphitrite(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    woman = Woman(human)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    head = Head(woman)
    skirt = make_chiton_skirt(woman.trunk_tree, center_y)
    top = make_top(woman, inside_chiton)
    wrap = make_wrap(tree_of(woman, skirt), center_y, WAIST - 0.01, lambda a: 0.34 - 0.17 * cos(a - 0.5), CAPE, flare=0.012)
    add_roll(wrap, tree_of(woman, top), center_y, WAIST, CAPE, thick=0.018)
    wrap.name = "himation"
    sash = make_sash(woman, tree_of(woman, top, skirt, wrap, shoulder_end=0.165), center_y, WAIST, CAPE, front_end=0.60, shoulder=0.104, wide=0.040, back_ends=(-0.115, 0.115))
    woman.skin_tree = OverClothes(woman.skin_tree, tree_of(woman, top, sash))
    hair = make_loose_hair(woman, end=1.10, in_front=0.13)
    woman.look_again()
    parts = [
        make_body(woman, joints, HEM, WAIST, inside_chiton), make_face(woman, brow_hairs=230, brow_width=0.0020, brow_arch=1.5, brow_drop=0.0048),
        hair, top, skirt, wrap, sash, make_sea_crown(head), make_hair_net(head), make_pearls(woman, joints, head),
    ]
    finished = [part.finish(human, armature) for part in parts]
    soften_face(finished[0], woman)
    return finished

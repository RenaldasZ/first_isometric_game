"""Ariadne: long black locks, a tight bodice, a skirt of many flounces, golden jewels and a ball of thread.

Women of Crete are painted like this in the palace of Knossos, see docs/zinios.md.

Used by convert_heroine.py, runs inside Blender. x = to her left, y = backward, z = up, in map tiles.
"""
import random
from math import cos, exp, pi, sin

import bpy
from heracles_outfit import FUR
from hero_outfit import CAPE, CLOTH, KNEE, Part, body_radius, leg_weights, make_skirt, smooth
from heroine_outfit import WAIST, Head, Woman, add_lock, add_tube, make_body, make_face, make_loose_hair, make_top, soften_face
from jewels import add_ball, add_band, add_cord, around_limb, necklace
from mathutils import Vector

HEM = 0.055
FLOUNCES = 6
BAND = 0.082  # how high over the middle of the head the golden band is
ONLY_HEAD = {"Head": 1}
rng = random.Random(21)


def inside_bodice(p):
    """A round neckline and short sleeves."""
    x = abs(p.x)
    neckline = 1.300 + 0.150 * smooth(0.035, 0.100, x) if p.y < 0.03 else 1.43
    sleeve = 0.300 - (x * 0.80 + (1.36 - p.z) * 0.60) if x > 0.135 else 1
    return min(neckline - p.z, sleeve, p.z - WAIST + 0.04)


# --- Hair ---

def add_forehead_curls(part, head):
    """A row of small curls under the band."""
    for n in range(9):
        aside = (n - 4) * 0.125 + rng.gauss(0, 0.012)
        root = head.surface(Vector((sin(aside) * 0.10, -cos(aside) * 0.10, BAND - 0.002)), 0.006)
        out = Vector((sin(aside), -cos(aside), 0))
        side, turn, size = Vector((cos(aside), sin(aside), 0)), 1 if n < 4 or n == 4 and rng.random() < 0.5 else -1, rng.uniform(0.0050, 0.0066)
        path = []
        for k in range(18):
            t = k / 17
            a, r = -pi / 2 + turn * t * 2.8 * pi, size * (1 - 0.75 * t)
            p = root + side * r * cos(a) + Vector((0, 0, -size * 1.2 - r * sin(a)))
            spot, normal, _, _ = head.woman.skin_tree.find_nearest(p)
            path.append(spot + normal * (0.0035 + 0.003 * t) + out * 0.001)
        add_tube(part, path, lambda t: 0.0023 * (1 - 0.5 * t), 6, rng.random(), lambda t: ONLY_HEAD)


def add_side_locks(part, jewels, woman, head):
    """Two long locks fall from the temples over the chest, each twisted of two strands, with golden beads on them."""
    for side in (1, -1):
        for n, (turn, end, x) in enumerate(((1.42, 1.10, 0.090), (1.56, 1.05, 0.112))):
            start = head.surface(Vector((side * sin(turn), -cos(turn), -0.10)), 0.012)
            middle, count = [], 70
            for k in range(count):
                t = k / (count - 1)
                z = start.z + (end - start.z) * t
                lying = smooth(woman.eye.z - 0.11, 1.33, z)
                chest = woman.skin_tree.ray_cast(Vector((side * x, -1, min(max(z, 1.21), 1.33))), Vector((0, 1, 0)))[0]
                middle.append(Vector((start.x + (side * x - start.x) * lying, start.y + (chest.y - 0.022 - start.y) * lying, z)))

            def weights(t, middle=middle):
                share = smooth(woman.eye.z - 0.09, 1.33, middle[round(t * (count - 1))].z)
                return {"Head": 1 - share, "Spine2": share}

            for strand in (0, pi):
                path = [p + Vector((cos(p.z * 150 + strand), sin(p.z * 150 + strand), 0)) * 0.0040 for p in middle]
                add_tube(part, path, lambda t: 0.0056 * (1 - 0.6 * smooth(0.8, 1, t)), 7, rng.random(), weights)
            for k in (24, 38, 52, 64):
                add_ball(jewels, middle[k], Vector((0.0112, 0.0112, 0.0062)), weights(k / (count - 1)), sides=10)


# --- Clothes ---

def make_flounces(woman, center_y, human, armature):
    """Every flounce lies over the next one. They change color: one of the cloth, one of the mantle, all with a golden edge."""
    part, tree = Part("skirt"), woman.trunk_tree
    sides, rows = 120, 7
    waist = [body_radius(tree, center_y, WAIST, 2 * pi * s / sides) for s in range(sides)]
    hips = [max(body_radius(tree, center_y, WAIST - 0.04 * (i + 1), 2 * pi * s / sides) for i in range(7)) for s in range(sides)]

    def even(radii, s):
        near = [radii[(s + k) % sides] for k in range(-8, 9)]
        return max(sum(near) / len(near), radii[s])

    def bell(z, s):
        """How wide the skirt is at this height."""
        t = (WAIST - z) / (WAIST - HEM)
        return even(waist, s) + (even(hips, s) - even(waist, s)) * smooth(0, 0.24, t) + 0.016 + 0.105 * t

    tall = (WAIST - HEM) / FLOUNCES
    for n in range(FLOUNCES):
        top, bottom = WAIST - n * tall + (0.035 if n else 0), WAIST - (n + 1) * tall
        grid = []
        for row in range(rows):
            t, ring = row / (rows - 1), []
            for s in range(sides):
                a = 2 * pi * s / sides
                fold = 0.5 + 0.5 * sin(a * 34 + n * 1.7 + 0.9 * sin(a * 5))
                dip = 0.030 * exp(-((a - 1.5 * pi) / 0.30) ** 2) * (n + 1 < FLOUNCES)  # lower in front, like in the paintings
                z = top + (bottom - top) * t - dip * smooth(0, 0.6, t if n == 0 else 1)
                r = bell(max(z, HEM), s) + 0.004 + 0.020 * t * t + 0.013 * fold * t - (0.012 * (1 - t) if n else 0)
                x = cos(a) * r
                height = (WAIST - z) / (WAIST - HEM)
                weights = leg_weights(x, 0.88 * smooth(0.05, 0.6, height), 0.65 * smooth(KNEE + 0.10, KNEE - 0.12, z))
                ring.append(part.add(
                    Vector((x, center_y + sin(a) * r, z)), (0.96 * t, 0.35 + 0.65 * fold if n % 2 == 0 else fold, CLOTH if n % 2 == 0 else CAPE, 0), weights))
            grid.append(ring)
        for one, two in zip(grid, grid[1:]):
            part.faces += [(one[s], two[s], two[(s + 1) % sides], one[(s + 1) % sides]) for s in range(sides)]
    cloth, belt = make_skirt(tree, center_y, human, armature, WAIST, HEM)
    bpy.data.objects.remove(cloth)  # she wears flounces instead
    return [part.finish(human, armature), belt]


# --- Jewels ---

def make_jewels(woman, joints, head):
    part = Part("jewels")
    for line, size, step in ((necklace(woman, 0.072, 1.415, 1.352, 0.008), 0.0050, 1), (necklace(woman, 0.088, 1.405, 1.320, 0.009, 47), 0.0062, 1)):
        add_cord(part, line, 0.0016, lambda k, line=line: woman.bones_near(line[k]))
        for p in line[::step]:
            add_ball(part, p, size, woman.bones_near(p))
    drop = necklace(woman, 0.088, 1.405, 1.320, 0.010, 47)[23]
    add_ball(part, drop + Vector((0, 0, -0.016)), Vector((0.0075, 0.0045, 0.0120)), woman.bones_near(drop))
    for side in ("Left", "Right"):
        shoulder, elbow, wrist = joints[f"{side}Arm"], joints[f"{side}ForeArm"], joints[f"{side}Hand"]
        for start, end, share, thick, bone in ((elbow, wrist, 0.90, 0.0052, "ForeArm"), (elbow, wrist, 0.84, 0.0034, "ForeArm"), (shoulder, elbow, 0.74, 0.0055, "Arm")):
            add_cord(part, around_limb(woman.skin_tree, start, end, share, 0.003), thick, {side + bone: 1}, is_round=True)

    def low(a):
        return BAND - 0.004 * (1 - cos(a))

    def lilies(a):
        near = min(a, 2 * pi - a)
        return low(a) + 0.010 + sum(tall * exp(-((near - at) / 0.050) ** 2) for at, tall in ((0, 0.026), (0.24, 0.018), (0.46, 0.012)))

    add_band(part, head, 0.030, low, lilies, 0.027)
    return part


def make_thread(woman, center_y):
    """A ball of wool that hangs at her left hip."""
    part = Part("thread")
    r = body_radius(woman.trunk_tree, center_y, WAIST - 0.12, 0.35 * -pi / 2)
    a = -0.62
    center = Vector((cos(a) * (r + 0.075), center_y + sin(a) * (r + 0.075), WAIST - 0.135))
    hips, size = {"Hips": 0.75, "LeftUpLeg": 0.25}, 0.036
    add_ball(part, center, size * 0.95, hips, FUR, 0.60, 14)
    for n in range(26):  # threads wound around it every way
        pole = Vector([rng.gauss(0, 1) for _ in range(3)]).normalized()
        one = pole.cross(Vector((0.3, 0.2, 1))).normalized()
        two, shift = pole.cross(one), rng.uniform(-0.5, 0.5)
        ring = [center + (pole * shift + (one * cos(b) + two * sin(b)) * (1 - shift * shift) ** 0.5) * size for b in (2 * pi * k / 26 for k in range(26))]
        add_cord(part, ring, 0.0026, hips, FUR, rng.uniform(0.80, 0.93), is_round=True, sides=5)
    top = Vector((cos(a) * (r + 0.020), center_y + sin(a) * (r + 0.020), WAIST - 0.01))
    add_cord(part, [top, top.lerp(center, 0.4) + Vector((0, -0.012, 0.01)), center + Vector((0, -0.006, size))], 0.0030, hips, FUR, 0.88)
    return part


def dress_ariadne(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    woman = Woman(human)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    head = Head(woman)
    hair = make_loose_hair(woman, end=1.06, in_front=0.0)
    jewels = make_jewels(woman, joints, head)
    add_forehead_curls(hair, head)
    add_side_locks(hair, jewels, woman, head)
    parts = [
        make_body(woman, joints, HEM, WAIST, inside_bodice), make_face(woman, brow_hairs=230, brow_width=0.0020, brow_drop=0.0036),
        hair, make_top(woman, inside_bodice, reach=0.40), jewels, make_thread(woman, center_y),
    ]
    finished = [part.finish(human, armature) for part in parts]
    soften_face(finished[0], woman)
    return finished + make_flounces(woman, center_y, human, armature)

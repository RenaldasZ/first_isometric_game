"""Poseidon: dark wet hair and a long beard, a wreath of golden leaves, and one dark blue himation on his bare body.

Old songs call him dark-haired, and vases show him with a wreath or a band, see docs/zinios.md.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
"""
import random
from math import cos, pi, sin

from drapery import add_roll, make_sash, make_wrap, tree_of
from heracles_outfit import beard_share, show_muscles
from hero_outfit import CLOTH, GOLD, HAIR, Part, smooth
from heroine_outfit import Head, Woman, add_lock, make_body, make_face
from jewels import add_cord, around_limb
from mathutils import Vector
from polyphemus_outfit import make_wild_hair

WAIST, HEM = 1.02, 0.085
ONLY_HEAD = {"Head": 1}
rng = random.Random(31)


def make_wavy_beard(woman):
    """Heavy locks that roll like waves. The middle ones reach his chest."""
    part, copies, places, areas = Part("beard"), {}, [], []
    for face in woman.skin:
        middle = sum((woman.points[i] for i in face), Vector()) / len(face)
        if beard_share(woman, middle) < 0.5 or max(woman.groups[i].get("lips", 0) for i in face) > 0.3 or abs(middle.x) > 0.1:
            continue
        for i in face:
            if i not in copies:
                copies[i] = part.add(woman.points[i] + woman.normals[i] * 0.003, (0.15, 0.4, HAIR, 0), ONLY_HEAD)
        part.faces.append(tuple(copies[i] for i in face))
        a, b, c = (woman.points[i] for i in face[:3])
        places.append(face)
        areas.append((b - a).cross(c - a).length)
    mouth = woman.mouth
    for face in rng.choices(places, areas, k=1150):
        shares = [rng.random() for _ in face]
        root = sum((woman.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        normal, shade, aside = woman.normals[face[0]], rng.random(), 1 if root.x > 0 else -1
        is_mustache = root.z > mouth.z + 0.002 and abs(root.x) < 0.032
        middle = smooth(0.075, 0.0, abs(root.x))
        long = rng.uniform(0.045, 0.060) if is_mustache else rng.uniform(0.026, 0.042) + 0.115 * middle * rng.uniform(0.6, 1)
        bunch = round(root.x * 70)  # locks that grow side by side roll together
        phase, path = bunch * 2.1 + rng.gauss(0, 0.35), []
        for k in range(14):
            t = k / 13
            if is_mustache:  # around the mouth and then down
                p = root + Vector((aside * 0.034 * sin(min(t * 1.5, 1) * pi / 2), -0.010 * sin(pi * t), -long * t ** 1.5))
            else:
                p = root + Vector(((bunch / 70 - root.x) * 0.6 * t + root.x * 0.10 * t, -0.030 * sin(min(t * 1.5, 1) * pi / 2), -long * t))
            p += normal * (0.003 + 0.011 * sin(pi * min(t * 1.4, 1) * 0.7))
            spot, away, _, _ = woman.trunk_tree.find_nearest(p)
            p += away * max(0.007 + 0.012 * t * shade - (p - spot).dot(away), 0)
            path.append(p + Vector((sin(phase + 10 * t), 0.7 * cos(phase + 10 * t), 0)) * 0.0075 * smooth(0.1, 0.7, t) * (0.4 + 0.6 * middle))
        wide = rng.uniform(0.0026, 0.0050)
        add_lock(part, path, Vector((0, woman.eye.y + 0.10, root.z)), lambda t: wide * (1 - 0.85 * smooth(0.6, 1, t)) + 0.0003,
                 shade, lambda t: 0.25 + 0.5 * t, lambda p: ONLY_HEAD)
    return part


def make_wreath(head):
    """A headband with leaves of wild celery, all of gold. They meet over the forehead."""
    part, band = Part("crown"), 0.066

    def spot(a, up, away):
        base = band - 0.034 * (1 - cos(a)) / 2 + up
        return head.surface(Vector((sin(a) * 0.10, -cos(a) * 0.10, base)), away)

    for up in (-0.0035, 0.0035):
        add_cord(part, [spot(2 * pi * k / 72, up, 0.028 - 0.005 * cos(2 * pi * k / 72)) for k in range(72)], 0.0032, ONLY_HEAD, is_round=True)

    def leaf(root, along, out, size):
        """Three rounded lobes, bent a little away from the hair."""
        side = along.cross(out).normalized()
        for turn, long in ((0, 1.0), (0.75, 0.72), (-0.75, 0.72)):
            way = along * cos(turn) + side * sin(turn)
            across = way.cross(out).normalized()
            rows = []
            for k in range(6):
                t = k / 5
                wide = size * 0.24 * sin(pi * min(t * 0.86 + 0.10, 1)) ** 0.8
                middle = root + way * size * long * t + out * (0.003 + 0.010 * t * t)
                rows.append([part.add(middle + across * wide * w + out * (0.0022 * (1 - abs(w))), (0.5, 0.5, GOLD, 0), ONLY_HEAD) for w in (-1, 0, 1)])
            for one, two in zip(rows, rows[1:]):
                part.faces += [(one[j], one[j + 1], two[j + 1], two[j]) for j in (0, 1)]

    for side in (1, -1):
        for n in range(13):
            a = side * (2.75 - 2.62 * n / 12)  # from the back to the forehead
            away = 0.036 - 0.009 * n / 12  # behind the ears the hair is thicker
            here, next_one = spot(a, 0, away), spot(a - side * 0.12, 0, away)
            forward = (next_one - here).normalized()
            out = Vector((here.x, here.y - head.middle.y, 0)).normalized()
            for up in (0.62, -0.30):
                leaf(here, (forward + Vector((0, 0, up + rng.uniform(-0.10, 0.10)))).normalized(), out, (0.026 + 0.010 * n / 12) * (1 if up > 0 else 0.72))
    return part


def make_arm_rings(woman, joints):
    part = Part("jewels")
    for side in ("Left", "Right"):
        elbow, wrist = joints[f"{side}ForeArm"], joints[f"{side}Hand"]
        along = (wrist - elbow).normalized()
        for share, thick in ((0.72, 0.0050), (0.90, 0.0050)):
            add_cord(part, around_limb(woman.skin_tree, elbow, wrist, share, 0.004), thick, {f"{side}ForeArm": 1}, is_round=True)
        for turn in range(2):  # two waves between them
            ring = around_limb(woman.skin_tree, elbow, wrist, 0.81, 0.004, points=48)
            wave = [p + along * 0.010 * sin(2 * pi * k / 48 * 6 + pi * turn) for k, p in enumerate(ring)]
            add_cord(part, wave, 0.0028, {f"{side}ForeArm": 1}, is_round=True)
    return part


def dress_poseidon(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    man = Woman(human)  # the class is called so, but it knows any body from MPFB
    show_muscles(man, amount=0.45)
    mouth = [man.points[i] for i in man.of("lips", 0.5)]
    man.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [man.points[i].y for i in man.of("body") if abs(man.points[i].z - WAIST) < 0.02 and man.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    himation = make_wrap(man.trunk_tree, center_y, WAIST, lambda a: HEM + 0.05 - 0.05 * cos(a - 0.6), CLOTH, flare=0.045)
    add_roll(himation, man.trunk_tree, center_y, WAIST, CLOTH, thick=0.027)
    sash = make_sash(man, tree_of(man, himation, shoulder_end=0.225), center_y, WAIST, CLOTH, front_end=0.52, shoulder=0.140, wide=0.060)
    parts = [
        make_body(man, joints, HEM, WAIST, lambda p: 0.0),
        make_face(man, brow_hairs=480, brow_width=0.0036, brow_arch=0.7, brow_height=0.0200, brow_drop=-0.0008),
        make_wild_hair(man), make_wavy_beard(man), make_wreath(Head(man)), himation, sash, make_arm_rings(man, joints),
    ]
    return [part.finish(human, armature) for part in parts]

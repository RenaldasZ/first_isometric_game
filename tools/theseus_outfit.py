"""Theseus: the older brother of all players. He has sat wounded in the labyrinth for many days.

Plutarch tells that he cut only the front of his hair, so that no enemy could hold him by it (Theseus, 5). On his feet are
the sandals that he found under the stone. He tore a strip from his tunic, and with it he tied up the right leg.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
Linen and leather are painted like the lion skin of Heracles: red = tone from black over brown and golden to white.
"""
import random
from math import atan2, cos, exp, pi, sin

from heracles_outfit import FUR, make_beard
from hero_outfit import CAPE, Part, make_skirt, smooth
from heroine_outfit import Head, Woman, add_lock, lies_on_back, make_body, make_face, make_top
from icarus_outfit import free_the_lap
from jewels import add_cord, around_limb
from mathutils import Vector

WAIST, HEM = 1.03, 0.60
LEATHER, LINEN, BLOOD = 0.27, 0.82, 0.20  # tones
SOLE = 0.010
TORN_AT, TORN_WIDE = -0.95, 0.62  # where the strip is missing: 0 = at his left side, -90 degrees = in front
rng = random.Random(41)


def inside_tunic(p):
    """How far a point is inside the edges of the tunic. It covers both shoulders and has no sleeves."""
    x = abs(p.x)
    neckline = 1.375 + 0.09 * smooth(0.0, 0.085, x) if x < 0.092 else 1.6
    armhole = 0.178 + 0.10 * (1.34 - p.z)
    return min(neckline - p.z, armhole - x, p.z - WAIST + 0.04)


# --- Hair ---

def make_hair(person):
    """Short above the forehead and long behind."""
    part, head = Part("short_hair"), Head(person)
    head.add_cap(part)
    places, areas = [], []
    for face in person.skin:
        if head.scalp.issuperset(face):
            a, b, c = (person.points[i] for i in face[:3])
            places.append(face)
            areas.append((b - a).cross(c - a).length)
    crown = Vector((0.03, 0.30, 0.95)).normalized()
    chin = person.eye.z - 0.105
    on_neck = lies_on_back(person, chin + 0.03, 1.32)
    for face in rng.choices(places, areas, k=1500):
        shares = [rng.random() for _ in face]
        root = sum((person.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        out = (root - head.middle).normalized()
        behind = smooth(-0.02, 0.32, out.y)  # 0 = above the face, 1 = at the back
        way = out - crown * out.dot(crown)
        way = way.normalized() + Vector([rng.gauss(0, 0.16 + 0.7 * smooth(0.88, 0.99, out.dot(crown))) for _ in range(3)])
        way = (way - out * way.dot(out)).normalized()
        low = smooth(0.0, -0.5, out.z)
        long = rng.uniform(0.018, 0.031) * (1 - behind) + (rng.uniform(0.12, 0.175) * (1 - 0.5 * low)) * behind
        lift = rng.uniform(0.003, 0.013) + 0.005 * (1 - behind)
        path = _fall(person, head, root + out * 0.003, way, long, lift, rng.uniform(0, 2 * pi))
        wide = rng.uniform(0.0040, 0.0064)
        add_lock(
            part, path, head.middle, lambda t: wide * smooth(-0.3, 0.2, t) * (1 - 0.8 * smooth(0.55, 1, t)) + 0.0003,
            rng.random(), lambda t: 0.22 + 0.45 * smooth(0, 0.6, t), on_neck,
        )
    return part


def _fall(person, head, start, way, long, lift, phase, steps=9):
    """A lock lies on the head as long as there is a head under it. Then it hangs, and rests on the neck and shoulders."""
    path, place, step = [start], start, long / steps
    for k in range(1, steps + 1):
        t = k / steps
        leaves = smooth(-0.02, -0.07, place.z - head.middle.z)
        way = (way + Vector((0, 0, -1)) * (0.16 + 0.6 * leaves) * min(step / 0.010, 1.5)).normalized()
        side = way.cross((place - head.middle).normalized())
        place = place + way * step + side * 0.0022 * sin(phase + 7 * t)  # a soft wave
        away = 0.004 + lift * smooth(0, 0.35, t)
        on_head = head.surface(place - head.middle, away)
        if place.z > head.middle.z - 0.06 and (place - head.middle).length < (on_head - head.middle).length:
            place = on_head
        spot, normal, _, _ = person.skin_tree.find_nearest(place)
        if (place - spot).dot(normal) < away:
            place = spot + normal * away
        path.append(place)
        if leaves < 0.5:  # it lies along the head and does not fly away
            out = (place - head.middle).normalized()
            way = (way - out * max(way.dot(out), 0)).normalized()
    return path


# --- Clothes ---

def tear_the_hem(skirt, center_y):
    """A dark red border runs along the hem, but in one place a strip is missing and the threads hang."""
    colors = skirt.data.color_attributes["Color"].data
    to_mesh = skirt.matrix_world.inverted()
    for i, vertex in enumerate(skirt.data.vertices):
        place = skirt.matrix_world @ vertex.co
        around = atan2(place.y - center_y, place.x)
        t, fold = colors[i].color[0], colors[i].color[1]
        torn = smooth(TORN_WIDE, TORN_WIDE - 0.10, abs(around - TORN_AT))
        edge = HEM + torn * (0.105 + 0.022 * sin(around * 23) + 0.012 * sin(around * 51 + 1))
        if place.z < edge:
            place.z = edge
            vertex.co = to_mesh @ place
        elif 0.80 < t < 0.95 and torn < 0.5:
            colors[i].color = (t, fold, CAPE, 0)


def leave_out_right_thigh(body):
    """When he sits, the cloth lies close on the straight leg. Skin that is under it would come through."""
    def is_under_cloth(i):
        place = body.vertices[i]
        return place.x < 0 and HEM + 0.015 < place.z < WAIST and body.colors[i][1] < 0.2  # not a hand
    body.faces = [face for face in body.faces if not all(is_under_cloth(i) for i in face)]
    return body


def make_bandage(person, joints):
    """The strip goes around the leg many times, and old blood has come through it."""
    part = Part("bandage")
    start, end = joints["RightLeg"], joints["RightFoot"]
    turns, points, rows = 8, 28, []
    for k in range(turns * points + 1):
        a = 2 * pi * k / points
        share = 0.20 + 0.50 * k / (turns * points)
        row = []
        for across, away in ((-0.040, 0.0055), (-0.030, 0.0085), (0.0, 0.0100), (0.030, 0.0092), (0.040, 0.0065)):
            ring = around_limb(person.skin_tree, start, end, share + across + 0.010 * sin(a * 1.31), away + 0.0010 * sin(a * 3 + k * 0.05), points)
            place = ring[k % points]
            stain = exp(-((share + across - 0.42) / 0.10) ** 2 - ((((a % (2 * pi)) - 2.1 + pi) % (2 * pi) - pi) / 0.75) ** 2)
            tone = LINEN - 0.10 * (abs(across) > 0.035) + rng.gauss(0, 0.012)
            row.append(part.add(place, (tone + (BLOOD - tone) * min(stain * 1.3, 1), 0.45, FUR, 0), person.bones_near(place)))
        rows.append(row)
    for one, two in zip(rows, rows[1:]):
        part.faces += [(one[c], one[c + 1], two[c + 1], two[c]) for c in range(4)]
    knot = around_limb(person.skin_tree, start, end, 0.24, 0.013, points)[12]
    for way in (Vector((-0.5, -0.3, -1)), Vector((0.45, -0.4, -0.9))):
        path = [knot + way.normalized() * 0.011 * n + Vector((0, -0.006 * sin(n), 0)) for n in range(5)]
        add_cord(part, path, lambda n: 0.0062 - 0.0006 * n, person.bones_near(knot), FUR, LINEN)
    return part


def make_sandals(person, joints):
    """A leather sole, and straps over the toes, over the foot and around the ankle."""
    part = Part("sandals")
    for name, sign in (("Left", 1), ("Right", -1)):
        foot = [p for i in person.of("body") if (p := person.points[i]).z < 0.10 and p.x * sign > 0]
        low = [p for p in foot if p.z < 0.030]
        front, back = min(p.y for p in low) - 0.006, max(p.y for p in low) + 0.004
        rows, count = [], 26
        for k in range(count):
            y = front + (back - front) * k / (count - 1)
            near = [p.x for p in low if abs(p.y - y) < 0.014]
            left, right = max(near) + 0.004, min(near) - 0.004
            round_ = min(1, (1 - (1 - min(k, count - 1 - k) / 3.0) ** 2) ** 0.5 if min(k, count - 1 - k) < 3 else 1)
            middle, half = (left + right) / 2, (left - right) / 2 * max(round_, 0.35)
            on = person.bones_near(Vector((middle, y, 0.0)))
            rows.append([part.add(Vector((middle + u * half, y, z)), (LEATHER - 0.08 * (z < 0), 0.5, FUR, 0), on)
                         for u, z in ((-1, -SOLE), (-1, 0.003), (1, 0.003), (1, -SOLE))])
        for one, two in zip(rows, rows[1:]):
            part.faces += [(one[c], one[(c + 1) % 4], two[(c + 1) % 4], two[c]) for c in range(4)]
        part.faces += [tuple(rows[0]), tuple(rows[-1])]
        long = back - front
        for share, lean in ((0.24, 0.0), (0.40, 0.012), (0.56, 0.030)):
            _strap(part, person, foot, front + long * share, lean)
        for share in (0.90, 0.955):
            ring = around_limb(person.skin_tree, joints[f"{name}Leg"], joints[f"{name}Foot"], share, 0.0035)
            add_cord(part, ring, 0.0042, lambda k, ring=ring: person.bones_near(ring[k]), FUR, LEATHER, is_round=True)
    return part


def _strap(part, person, foot, y, lean):
    """A flat strap from one side of the sole over the foot to the other. lean: how much farther back its top is."""
    near = [p for p in foot if abs(p.y - y) < 0.014]
    left, right = max(p.x for p in near), min(p.x for p in near)
    middle, rows = Vector(((left + right) / 2, y, 0.012)), []
    for k in range(17):
        a = pi * k / 16
        row = []
        for wide in (-0.0075, 0.0075):
            aim = middle + Vector((0, wide + lean * sin(a), 0))
            way = Vector((cos(a), 0, sin(a) * 1.1)).normalized()
            spot = person.skin_tree.ray_cast(aim + way * 0.12, -way, 0.12)[0] or aim + way * 0.03
            row.append(part.add(spot + way * 0.0040, (LEATHER + 0.03, 0.5, FUR, 0), person.bones_near(spot)))
        rows.append(row)
    for one, two in zip(rows, rows[1:]):
        part.faces.append((one[0], one[1], two[1], two[0]))


def dress_theseus(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    person = Woman(human)  # the class is called so, but it knows any body from MPFB
    mouth = [person.points[i] for i in person.of("lips", 0.5)]
    person.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [person.points[i].y for i in person.of("body") if abs(person.points[i].z - WAIST) < 0.02 and person.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    parts = [
        leave_out_right_thigh(make_body(person, joints, HEM, WAIST, inside_tunic)),
        make_face(person, brow_hairs=420, brow_width=0.0031, brow_arch=0.9, brow_height=0.0205, brow_drop=0.0012),
        make_hair(person), make_beard(person, count=1200, long=0.28), make_top(person, inside_tunic, WAIST),
        make_bandage(person, joints), make_sandals(person, joints),
    ]
    finished = [part.finish(human, armature) for part in parts]
    skirt, belt = make_skirt(person.trunk_tree, center_y, human, armature, WAIST, HEM, loose=0.8)
    tear_the_hem(skirt, center_y)
    free_the_lap(armature, skirt, center_y)
    return [*finished, skirt, belt]

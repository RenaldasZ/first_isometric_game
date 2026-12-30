"""King Minos: a long robe, a purple cloak, a combed grey beard, and a golden crown with the horns of a bull.

His ring is a part of its own: he throws it into the sea.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
"""
import random
from math import cos, exp, pi, sin

from heracles_outfit import beard_share, bent_line
from hero_outfit import CAPE, HAIR, KNEE, Part, leg_weights, make_skirt, smooth
from heroine_outfit import Head, Woman, add_lock, make_body, make_face, make_loose_hair, make_top
from jewels import add_ball, add_band, add_cord, around_limb, necklace, on_front
from mathutils import Vector
from mathutils.bvhtree import BVHTree

WAIST, HEM = 1.03, 0.085
ONLY_HEAD = {"Head": 1}
rng = random.Random(17)


def inside_robe(p):
    """High at the neck, with sleeves to the middle of the upper arm."""
    x = abs(p.x)
    neckline = 1.405 + 0.10 * smooth(0.040, 0.090, x) if p.y < 0.03 else 1.50
    sleeve = 0.345 - (x * 0.80 + (1.40 - p.z) * 0.60) if x > 0.15 else 1
    return min(neckline - p.z, sleeve, p.z - WAIST + 0.04)


def make_combed_beard(woman):
    """Wavy locks side by side, and the longest are in the middle."""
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
    for face in rng.choices(places, areas, k=1500):
        shares = [rng.random() for _ in face]
        root = sum((woman.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        normal, shade = woman.normals[face[0]], rng.random()
        aside = 1 if root.x > 0 else -1
        is_mustache = root.z > mouth.z + 0.002 and abs(root.x) < 0.032
        middle = smooth(0.075, 0.0, abs(root.x))
        end = mouth.z - 0.060 - 0.085 * middle - rng.uniform(0, 0.018)  # all end on one line, as if cut
        long = rng.uniform(0.034, 0.046) if is_mustache else max(root.z - end, 0.022)
        drift, path = rng.gauss(0, 0.006), []
        for k in range(12):
            t = k / 11
            if is_mustache:
                p = root + Vector((aside * 0.030 * sin(min(t * 1.5, 1) * pi / 2), -0.007 * sin(pi * t), -long * t ** 1.5))
            else:
                p = root + Vector(((drift - root.x * 0.22) * t, -0.022 * sin(min(t * 1.6, 1) * pi / 2), -long * t))
            p += normal * (0.003 + 0.009 * sin(pi * min(t * 1.4, 1) * 0.7))
            spot, away, _, _ = woman.trunk_tree.find_nearest(p)
            p += away * max(0.006 + 0.010 * t * shade - (p - spot).dot(away), 0)
            path.append(p + Vector((0.0032 * sin(p.z * 190 + root.x * 40), 0, 0)) * smooth(0.1, 0.4, t))
        wide = rng.uniform(0.0020, 0.0036)
        add_lock(part, path, Vector((0, woman.eye.y + 0.10, root.z)), lambda t: wide * (1 - 0.8 * smooth(0.7, 1, t)) + 0.0003,
                 shade, lambda t: 0.25 + 0.45 * t, lambda p: ONLY_HEAD)
    return part


def make_crown(woman, head):
    """A band with a wavy edge, and over the forehead two horns: the sign of Crete."""
    part = Part("crown")

    def low(a):
        return 0.070 - 0.004 * (1 - cos(a))

    def waves(a):
        near = min(a, 2 * pi - a)
        return low(a) + 0.030 + 0.014 * abs(cos(near * 5)) ** 1.5 + 0.012 * exp(-(near / 0.35) ** 2)

    add_band(part, head, 0.028, low, waves, 0.024)
    for height, thick in ((0.003, 0.0040), (0.026, 0.0030)):  # raised edges
        ring = []
        for k in range(72):
            a = 2 * pi * k / 72
            base = low(a) - 0.028 * (1 - cos(a)) / 2
            on_skull = head.surface(Vector((sin(a) * 0.10, -cos(a) * 0.10, base)), 0.025)
            ring.append(Vector((on_skull.x, on_skull.y, head.middle.z + base + height)))
        add_cord(part, ring, thick, ONLY_HEAD, is_round=True)
    front = head.surface(Vector((0, -0.10, 0.070)), 0.030)
    front.z = head.middle.z + 0.090
    for side in (1, -1):
        horn = bent_line([
            front + Vector((0, 0, -0.006)), front + Vector((side * 0.020, -0.004, -0.004)), front + Vector((side * 0.038, -0.004, 0.014)),
            front + Vector((side * 0.041, -0.002, 0.040)), front + Vector((side * 0.032, 0.002, 0.066)),
        ], 6)
        add_cord(part, horn, lambda k: 0.0088 * (1 - 0.88 * smooth(4, 24, k)) + 0.0006, ONLY_HEAD, sides=10)
    add_ball(part, front + Vector((0, -0.006, -0.006)), Vector((0.0125, 0.0065, 0.0125)), ONLY_HEAD, sides=12)
    return part


def make_king_jewels(woman, joints):
    """A broad collar over the robe, and arm rings."""
    part = Part("jewels")
    for row, (low, wide) in enumerate(((1.350, 0.092), (1.330, 0.100), (1.308, 0.108))):
        line = necklace(woman, wide, 1.425 - row * 0.008, low, 0.020, 45)
        add_cord(part, line, 0.0024, lambda k, line=line: woman.bones_near(line[k]))
        for p in line:
            add_ball(part, p, Vector((0.0050, 0.0040, 0.0085)), woman.bones_near(p), sides=6)
    spot = on_front(woman, 0, 1.283, 0.022)
    add_ball(part, spot, Vector((0.020, 0.006, 0.020)), woman.bones_near(spot), sides=16)
    for side in ("Left", "Right"):
        ring = around_limb(woman.skin_tree, joints[f"{side}ForeArm"], joints[f"{side}Hand"], 0.86, 0.004)
        for shift in (0, 1, 2):
            along = (joints[f"{side}Hand"] - joints[f"{side}ForeArm"]).normalized() * 0.008 * shift
            add_cord(part, [p - along for p in ring], 0.0050, {f"{side}ForeArm": 1}, is_round=True)
    return part


def make_ring(woman, joints):
    """A golden ring with an oval seal, on the ring finger of his right hand."""
    part, start, end = Part("ring"), joints["RightHandRing1"], joints["RightHandRing2"]
    along = (end - start).normalized()
    across = (joints["RightHandMiddle1"] - joints["RightHandPinky1"]).normalized()
    up = along.cross(across).normalized()
    if up.dot(woman.bones_out(start)) < 0:
        up = -up
    middle = start.lerp(end, 0.55)
    circle = [middle + (across * cos(a) + up * sin(a)) * 0.0088 for a in (2 * pi * k / 20 for k in range(20))]
    add_cord(part, circle, 0.0019, {"RightHandRing1": 1}, is_round=True)
    seal = [middle + up * 0.0108 + along * (cos(a) * 0.0050) + across * (sin(a) * 0.0032) for a in (2 * pi * k / 16 for k in range(16))]
    add_cord(part, seal, 0.0034, {"RightHandRing1": 1}, is_round=True)
    return part


def make_cloak(king, robe_top, skirt):
    """It is pinned on both shoulders over the robe and falls down his back."""
    places = [*robe_top.vertices]
    faces = [face for face in robe_top.faces if max(robe_top.colors[i][0] for i in face) > 0.5]
    faces += [tuple(i + len(places) for i in polygon.vertices) for polygon in skirt.data.polygons]
    places += [skirt.matrix_world @ v.co for v in skirt.data.vertices]
    tree = BVHTree.FromPolygons(places, faces)
    part, pins = Part("cape"), Part("pins")
    columns, over_rows, rows, bottom = 57, 12, 34, 0.16

    def top_of(x, y):
        spot = tree.ray_cast(Vector((x, y, 1.62)), Vector((0, 0, -1)))[0]
        return spot.z if spot else 0

    def back_of(x, z):
        spot = tree.ray_cast(Vector((x, 1, z)), Vector((0, -1, 0)))[0]
        return spot.y if spot and spot.y > -0.02 else -0.02

    ends = []
    for row in range(over_rows):  # over the shoulders, from the pins to the back
        t = row / (over_rows - 1)
        ends = []
        for column in range(columns):
            u = 2 * column / (columns - 1) - 1
            x = 0.185 * u
            is_side = smooth(0.40, 0.62, abs(u))  # in the middle it lies behind the neck
            y = 0.075 + (-0.062 - 0.075) * (1 - t) * is_side
            z = max(top_of(x + a, y + b) for a in (-0.012, 0, 0.012) for b in (-0.012, 0, 0.012)) + 0.017
            z = min(z, 1.54) + 0.004 * sin(u * 38) * t
            place = Vector((x, y, z))
            part.add(place, (0.12, u * 0.5 + 0.5, CAPE, 0), king.bones_near(place))  # like the robe under it
            ends.append(place)
    reach = [place.y for place in ends]
    for row in range(1, rows + 1):  # cloth cannot go inward again below the widest part
        t = row / rows
        down, now = smooth(0.0, 0.5, t), []
        for column in range(columns):
            u = 2 * column / (columns - 1) - 1
            x = u * (0.185 + 0.075 * smooth(0, 0.9, t))
            z = ends[column].z + (bottom - ends[column].z) * t
            touch = max(back_of(x * k, z + up) for k in (0.55, 0.85, 1) for up in (-0.02, 0, 0.02))
            now.append(max(touch + 0.024 + 0.014 * t, reach[column] - 0.0015))
        for column in range(columns):
            u = 2 * column / (columns - 1) - 1
            near = now[max(column - 3, 0): column + 4]
            reach[column] = max(sum(near) / len(near), now[column])
            fold = (0.5 + 0.5 * sin(u * 21 + 0.7 * sin(t * 3))) * 0.030 * smooth(0, 0.5, t)
            x = u * (0.185 + 0.075 * smooth(0, 0.9, t))
            z = ends[column].z + (bottom - ends[column].z) * t
            place, low = Vector((x, reach[column] + fold, z)), (WAIST - z) / (WAIST - HEM)
            weights = {}  # near the shoulders it moves like the robe, lower down it hangs, and below the hips it follows the skirt
            legs = leg_weights(x, 0.88 * smooth(0.05, 0.6, low), smooth(KNEE + 0.10, KNEE - 0.12, z))
            for share, bones in ((1 - down, king.bones_near(place)), (down * 0.2 * (1 - smooth(0, 0.3, low)), {"Spine2": 1}),
                                 (down * (1 - 0.2 * (1 - smooth(0, 0.3, low))), legs)):
                for name, weight in bones.items():
                    weights[name] = weights.get(name, 0) + share * weight
            part.add(place, (max(t, 0.12), u * 0.5 + 0.5, CAPE, t * t), weights)
    for row in range(over_rows + rows - 1):
        for column in range(columns - 1):
            a = row * columns + column
            is_neck = row < over_rows - 1 and abs(2 * (column + 0.5) / (columns - 1) - 1) < 0.44
            if not is_neck:
                part.faces.append((a, a + 1, a + columns + 1, a + columns))
    for side in (1, -1):
        column = round((side * 0.74 + 1) / 2 * (columns - 1))
        add_ball(pins, part.vertices[column] + Vector((0, -0.006, -0.002)), Vector((0.019, 0.008, 0.017)),
                 part.weights[column], sides=14)
    return part, pins


class King(Woman):
    def bones_out(self, joint):
        """Which way the back of the hand looks near this joint: away from the palm."""
        spots = [self.normals[i] for i in self.of("body") if (self.points[i] - joint).length < 0.018]
        thumb_side = sum(spots, Vector())
        return thumb_side if thumb_side.length > 0.01 else Vector((-1, 0, 0))


def dress_minos(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    king = King(human)
    mouth = [king.points[i] for i in king.of("lips", 0.5)]
    king.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [king.points[i].y for i in king.of("body") if abs(king.points[i].z - WAIST) < 0.02 and king.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    robe = make_skirt(king.trunk_tree, center_y, human, armature, WAIST, HEM, loose=0.55, hips_at=0.24, flare=0.045)
    robe_top = make_top(king, inside_robe, WAIST, reach=0.42)
    parts = [
        make_body(king, joints, HEM, WAIST, inside_robe),
        make_face(king, brow_hairs=480, brow_width=0.0036, brow_arch=0.8, brow_height=0.0200, brow_drop=-0.0005),
        make_loose_hair(king, end=1.40, in_front=0.0, locks=400), make_combed_beard(king), make_crown(king, Head(king)),
        robe_top, make_king_jewels(king, joints), make_ring(king, joints),
        *make_cloak(king, robe_top, robe[0]),
    ]
    finished = [part.finish(human, armature) for part in parts]
    return [*finished, *robe]

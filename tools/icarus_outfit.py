"""Icarus: curly hair, a short tunic that leaves one shoulder bare, and the wings he makes himself.

The wings are folded on his back: two wooden rods on each side, feathers tied to them, and lumps of wax
over the knots. They are not finished, so many feathers are missing. Five of them are a part of their own:
the player brings them. The broken end of a rod is a part of its own too, because then he mends it.

A wing opens like a fan. The inner rod turns at the back, the outer one at the bend. Every row of feathers follows
two bones, one at each end of its rod: near the first end a feather points where the first one tells, near the last
end where the last one does, and its root never leaves the rod.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
The wings are painted like the lion skin of Heracles: red = tone from black over brown and golden to white.
"""
import random
from math import cos, pi, sin

import bpy
from heracles_outfit import FUR, bent_line
from hero_outfit import GOLD, HAIR, Part, make_skirt, smooth
from heroine_outfit import Head, Woman, add_lock, make_body, make_face, make_top
from mathutils import Vector

WAIST, HEM = 1.03, 0.62
ONLY_HEAD, ON_BACK = {"Head": 1}, {"Spine2": 1}
WOOD, WAX, TIP, GREY, WHITE = 0.44, 0.70, 0.0, 0.84, 0.98  # tones
SIDES = {1: "Left", -1: "Right"}
BROKEN_AT = 11  # which point of the outer rod
NEW_FEATHERS = {1: (4, 9), -1: (3, 6, 10)}  # their places on the outer rod
rng = random.Random(12)


def inside_tunic(p):
    """How far a point is inside the edges of the tunic: it goes from under the right arm over the left shoulder."""
    neckline = 1.335 + 1.05 * p.x if p.x < 0.075 else 1.6
    armhole = 0.152 + 0.20 * (1.34 - p.z) if p.z > 1.20 else 0.18 + 0.1 * (1.20 - p.z)
    return min(neckline - p.z, armhole - abs(p.x), p.z - WAIST + 0.04)


# --- Hair ---

def make_curls(person, count=1000):
    """Thick curls that nobody has combed. They are shorter on the neck and at the ears."""
    part, head = Part("short_hair"), Head(person)
    head.add_cap(part)
    places, areas = [], []
    for face in person.skin:
        if head.scalp.issuperset(face):
            a, b, c = (person.points[i] for i in face[:3])
            places.append(face)
            areas.append((b - a).cross(c - a).length)
    crown = Vector((0.05, 0.35, 0.93)).normalized()
    for face in rng.choices(places, areas, k=count):
        shares = [rng.random() for _ in face]
        root = sum((person.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        out = (root - head.middle).normalized()
        if out.z < -0.62:
            continue  # on the neck they would stick out
        away = (out - crown * out.dot(crown)).normalized()  # from the crown to all sides
        away = (away + Vector([rng.gauss(0, 0.35 + 0.8 * smooth(0.85, 0.98, out.dot(crown))) for _ in range(3)]))
        away = (away - out * away.dot(out)).normalized()
        side = out.cross(away)
        low = smooth(0.10, -0.40, out.z)
        front = smooth(0.45, 0.85, -out.y)
        long = rng.uniform(0.036, 0.062) * (1 - 0.45 * low) * (1 - 0.25 * front)
        round_, turns, phase = rng.uniform(0.0055, 0.0095) * (1 - 0.3 * low), rng.uniform(1.1, 1.9), rng.uniform(0, 2 * pi)
        lift = rng.uniform(0.008, 0.026) * (1 - 0.6 * low)
        path = []
        for k in range(11):
            t = k / 10
            a, r = phase + 2 * pi * turns * t, round_ * smooth(0, 0.3, t)
            p = root + away * (long * t + r * cos(a)) + side * r * sin(a) + out * (0.003 + lift * sin(pi * min(t * 1.1, 1) * 0.8) + r * 0.6 * sin(a))
            on_head = head.surface(p - head.middle, 0.004)
            if (p - head.middle).length < (on_head - head.middle).length:
                p = on_head
            path.append(p)
        wide = rng.uniform(0.0030, 0.0050)
        add_lock(
            part, path, head.middle, lambda t: wide * smooth(-0.2, 0.2, t) * (1 - 0.75 * smooth(0.6, 1, t)) + 0.0003,
            rng.random(), lambda t: 0.25 + 0.45 * smooth(0, 0.6, t), lambda p: ONLY_HEAD,
        )
    return part


# --- Wings ---

class Wings:
    """Collects rods, feathers, straps and wax into one part that moves together with his back."""

    def __init__(self, person):
        self.person, self.part = person, Part("wings")
        self.moves_with = ON_BACK  # what is added now
        self.joints = {}  # name of a bone: its place and its parent
        self.outer_rods = {}
        self.back = max(self.behind(x, z) for x in (-0.09, 0.01, 0.09) for z in (1.25, 1.33, 1.40))

    def root(self, side):
        """Where a wing is tied to the plate on his back, and turns."""
        return Vector((side * 0.065, self.back + 0.045, 1.33))

    def behind(self, x, z):
        """Where his back is at this place."""
        return self.person.skin_tree.ray_cast(Vector((x, 1, z)), Vector((0, -1, 0)))[0].y

    def rod(self, path, thick, tone, weights=None, material=FUR, flat=1.0, sides=8):
        """A stick, a cord or a strap. flat: how thick it is, compared with its width. weights: for all of it, or for every point."""
        rows, count = [], len(path)
        for k, center in enumerate(path):
            along = (path[min(k + 1, count - 1)] - path[max(k - 1, 0)]).normalized()
            high = Vector((0, 1, 0)) if flat == 1 else self.person.skin_tree.find_nearest(center)[1]
            high = (high - along * high.dot(along)).normalized()
            side = along.cross(high)
            knot = 1 + (0.12 * sin(k * 2.3) if material == FUR else 0)
            on = weights[k] if isinstance(weights, list) else weights or self.moves_with
            rows.append([
                self.part.add(center + (side * cos(a) + high * sin(a) * flat) * thick * knot, (tone, 0.5, material, 0), on)
                for a in (2 * pi * s / sides for s in range(sides))
            ])
        for one, two in zip(rows, rows[1:]):
            for s in range(sides):
                n = (s + 1) % sides
                self.part.faces.append((one[s], one[n], two[n], two[s]))
        self.part.faces += [tuple(rows[0]), tuple(rows[-1])]

    def lump(self, center, size, tone=WAX):
        """Wax over a knot, uneven like a drop."""
        rows, sides = [], 9
        for r in range(6):
            up = pi * r / 5
            rows.append([
                self.part.add(
                    center + Vector((sin(up) * cos(a), sin(up) * sin(a), cos(up) * 1.25)) * size * rng.uniform(0.85, 1.12),
                    (tone + rng.uniform(-0.03, 0.05), 0.6, FUR, 0), self.moves_with,
                ) for a in (2 * pi * s / sides for s in range(sides))
            ])
        for one, two in zip(rows, rows[1:]):
            for s in range(sides):
                n = (s + 1) % sides
                self.part.faces.append((one[s], one[n], two[n], two[s]))

    def winding(self, start, way, thick, turns=5):
        """A linen cord around a rod."""
        way = way.normalized()
        one = way.cross(Vector((0.2, 1, 0.1))).normalized()
        two = way.cross(one)
        steps = turns * 8
        path = [
            start + way * (k / steps - 0.5) * turns * 0.006 + (one * cos(2 * pi * k / 8) + two * sin(2 * pi * k / 8)) * thick
            for k in range(steps + 1)
        ]
        self.rod(path, 0.0032, 0.90, sides=5)

    def feather(self, root, way, face, long, wide, tone, tip=TIP, weights=None, bend=0.0):
        """One feather: a pale shaft and a vane with a few gaps. face: which way its flat side looks."""
        weights = weights or self.moves_with
        way = way.normalized()
        face = (face - way * face.dot(way)).normalized()
        side, shade = way.cross(face), rng.random()
        rows, count = [], 12
        gaps = {rng.randrange(3, count - 1): rng.uniform(0.55, 0.8) for _ in range(rng.randrange(2))}
        for k in range(count):
            t = k / (count - 1)
            center = root + way * long * t + face * long * 0.10 * sin(pi * t) + side * bend * long * t * t
            half = wide * smooth(0.02, 0.16, t) * (1 - smooth(0.72, 1.04, t) ** 1.6) + 0.0012
            half *= gaps.get(k, 1)
            now = tone + (tip - tone) * smooth(0.70, 0.79, t) + rng.gauss(0, 0.008)
            down = way * half * 0.55  # the edges of the vane point to the tip
            lift = face * half * 0.20
            rows.append([
                self.part.add(center - side * half * 0.75 + down - lift, (now - 0.04, shade, FUR, 0), weights),
                self.part.add(center - side * half * 0.08, (now, shade, FUR, 0), weights),
                self.part.add(center + face * 0.0022, (0.80 - 0.45 * t, 0.7, FUR, 0), weights),
                self.part.add(center + side * half * 0.08, (now, shade, FUR, 0), weights),
                self.part.add(center + side * half * 1.1 + down - lift, (now - 0.02, shade, FUR, 0), weights),
            ])
        for one, two in zip(rows, rows[1:]):
            self.part.faces += [(one[j], one[j + 1], two[j + 1], two[j]) for j in range(4)]

    def row_of_feathers(self, line, fans, ways, count, long, wide, missing, tone, out):
        """Feathers side by side along a rod. ways: where the first and the last one point. missing: which are not there yet.

        fans: the bones at both ends of the rod."""
        first, last = (self.joints[fan][0] for fan in fans)
        for n in range(count):
            t = (n + 0.5) / count
            if n in missing:
                continue
            at = t * (len(line) - 1)
            k = min(int(at), len(line) - 2)
            on_rod = line[k].lerp(line[k + 1], at - k)
            share = min(max((on_rod - first).dot(last - first) / (last - first).length_squared, 0), 1)
            root = on_rod + Vector((0, out + 0.0035 * (n % 2), 0))
            way = ways[0].lerp(ways[1], t) + Vector((rng.gauss(0, 0.035), rng.gauss(0, 0.02), 0))
            size = long[0] + (long[1] - long[0]) * t
            self.feather(root, way, Vector((rng.gauss(0, 0.12), 1, 0.05)), size * rng.uniform(0.95, 1.05), wide, tone + rng.gauss(0, 0.03),
                         tip=rng.choice((TIP, TIP, 0.12)), bend=rng.gauss(0, 0.03), weights={fans[0]: 1 - share, fans[1]: share})

    def add_wing(self, side, missing_long, missing_short, is_broken=False):
        """side: 1 = left. Both rods meet above the shoulder, and the long feathers hang from the outer one."""
        y = self.back
        name = SIDES[side]
        on_inner, on_outer = {f"{name}Wing": 1}, {f"{name}OuterWing": 1}
        self.moves_with = on_inner
        root, bend = self.root(side), Vector((side * 0.265, y + 0.105, 1.575))
        end = Vector((side * 0.315, y + 0.135, 0.93))
        inner = bent_line([root, root.lerp(bend, 0.5) + Vector((side * 0.012, 0.004, -0.012)), bend], 6)
        outer = bent_line([bend, bend.lerp(end, 0.4) + Vector((side * 0.030, 0.012, 0)), end], 8)
        self.outer_rods[side] = outer
        inner_fans, outer_fans = (f"{name}RootFan", f"{name}BendFan"), (f"{name}FirstFan", f"{name}LastFan")
        self.joints |= {
            f"{name}Wing": (root, "Spine2"), inner_fans[0]: (root, f"{name}Wing"), inner_fans[1]: (bend, f"{name}Wing"),
            f"{name}OuterWing": (bend, f"{name}Wing"), outer_fans[0]: (bend, f"{name}OuterWing"), outer_fans[1]: (end, f"{name}OuterWing"),
        }
        self.rod(inner, 0.0125, WOOD)
        self.moves_with = on_outer
        if is_broken:  # the end hangs on the cord
            cut = BROKEN_AT
            self.rod(outer[: cut + 1], 0.0105, WOOD)
            whole, self.part = self.part, Part("broken_rod")
            self.broken_rod = self.part
            broken = outer[cut] + Vector((side * 0.004, 0.012, 0.018))
            self.rod([broken + (p - outer[cut]) * 0.9 + Vector((side * 0.55 * (outer[cut].z - p.z), 0, 0)) for p in outer[cut:]], 0.0095, WOOD)
            self.winding(outer[cut], outer[cut + 1] - outer[cut], 0.0125, 6)
            self.part = whole
        else:
            self.rod(outer, 0.0105, WOOD)
        self.rod([root.lerp(bend, 0.55), outer[7]], 0.0075, WOOD - 0.06, [on_inner, on_outer])  # holds the two rods apart
        self.winding(bend, outer[1] - outer[0], 0.0145, 7)
        self.winding(outer[7], outer[8] - outer[7], 0.0125, 4)
        self.moves_with = on_inner
        self.winding(root, inner[1] - inner[0], 0.0150, 5)
        self.lump(bend + Vector((0, 0.012, 0.004)), 0.018)

        down = Vector((side * 0.02, 0.05, -1))
        self.row_of_feathers(outer, outer_fans, (down + Vector((-side * 0.16, 0, 0)), down + Vector((side * 0.16, 0, 0))), 14,
                             (0.66, 0.60), 0.036, missing_long, WHITE, 0.012)
        self.row_of_feathers(inner, inner_fans, (down + Vector((-side * 0.03, 0, 0)), down + Vector((-side * 0.14, 0, 0))), 9,
                             (0.44, 0.64), 0.036, missing_long, GREY, 0.012)
        for line, fans, count, long in ((outer[:14], outer_fans, 15, (0.24, 0.20)), (inner, inner_fans, 11, (0.19, 0.24))):  # short ones over them
            self.row_of_feathers(line, fans, (down, down + Vector((side * 0.05, 0, 0))), count, long, 0.026, missing_short, WHITE, 0.026)
        for line, moves_with, places in ((outer, on_outer, (3, 5, 9)), (inner, on_inner, (3, 7))):
            self.moves_with = moves_with
            for k in places:
                self.lump(line[k] + Vector((rng.gauss(0, 0.003), 0.020, -0.008)), rng.uniform(0.008, 0.013))

    def add_new_feathers(self):
        """Those that the player has found, and the mended rod. They are a part of their own, so the game can hide them until then."""
        self.part = Part("new_feathers")
        self.moves_with, rod = {"RightOuterWing": 1}, self.outer_rods[-1]
        self.rod(rod[BROKEN_AT:], 0.0105, WOOD)
        self.rod([p + Vector((0, 0.017, 0)) for p in rod[BROKEN_AT - 2: BROKEN_AT + 3]], 0.0070, WOOD - 0.10)  # a splint
        for k in (BROKEN_AT - 1, BROKEN_AT + 1):
            self.winding(rod[k] + Vector((0, 0.007, 0)), rod[k + 1] - rod[k], 0.0190, 6)
        for side, places in NEW_FEATHERS.items():
            fans = f"{SIDES[side]}FirstFan", f"{SIDES[side]}LastFan"
            down = Vector((side * 0.02, 0.05, -1))
            ways = down + Vector((-side * 0.16, 0, 0)), down + Vector((side * 0.16, 0, 0))
            self.row_of_feathers(self.outer_rods[side], fans, ways, 14, (0.66, 0.60), 0.036, set(range(14)) - set(places), WHITE, 0.012)
            for n in places:
                self.moves_with = {f"{SIDES[side]}OuterWing": 1}
                rod = self.outer_rods[side]
                self.lump(rod[round((n + 0.5) / 14 * (len(rod) - 1))] + Vector((0, 0.018, -0.006)), 0.012)
        return self.part

    def lifted(self, path, half):
        """The same line, but a strap of this width along it is nowhere under the skin."""
        for _ in range(4):
            free = []
            for k, p in enumerate(path):
                along = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
                normal = self.person.skin_tree.find_nearest(p)[1]
                side = along.cross(normal).normalized()
                push = 0
                for x in (-half, -half / 2, 0, half / 2, half):
                    spot, up, _, _ = self.person.skin_tree.find_nearest(p + side * x)
                    push = max(push, 0.020 - (p + side * x - spot).dot(up))
                free.append(p + normal * push)
            path = [free[0], *((a + b * 2 + c) / 4 for a, b, c in zip(free, free[1:], free[2:])), free[-1]]
        return path

    def even_weights(self, path):
        """A strap bends evenly: every point moves like the skin around it."""
        near, even = [self.person.bones_near(p) for p in path], []
        for k in range(len(path)):
            some = near[max(k - 4, 0): k + 5]
            even.append({name: sum(w.get(name, 0) for w in some) / len(some) for name in {n for w in some for n in w}})
        return even

    def add_harness(self):
        """Two straps go over the shoulders and under the arms to a wooden plate between the shoulder blades."""
        y, skin = self.back, self.person.skin_tree
        for z, wide in ((1.375, 0.105), (1.275, 0.090)):
            self.rod([Vector((x * wide, y + 0.034, z)) for x in (-1, -0.5, 0, 0.5, 1)], 0.0115, WOOD - 0.04)
        for x in (-0.065, 0.065):
            self.rod([Vector((x, y + 0.040, z)) for z in (1.42, 1.36, 1.30, 1.23)], 0.0105, WOOD)
            for z in (1.375, 1.275):
                self.winding(Vector((x, y + 0.038, z)), Vector((0.6, 0, 1)), 0.0165, 4)

        def on_skin(x, z, from_front):
            start = Vector((x, -1 if from_front else 1, z))
            spot, normal, _, _ = self.person.skin_tree.ray_cast(start, Vector((0, 1 if from_front else -1, 0)))
            return spot + normal * 0.020

        def over_shoulder(x, y):
            spot, normal, _, _ = skin.ray_cast(Vector((x, y, 1.56)), Vector((0, 0, -1)))
            return spot + normal * 0.020

        for side in (1, -1):
            under = max((p for p in self.person.points[:13380] if abs(p.z - 1.21) < 0.012 and p.x * side < 0.19), key=lambda p: p.x * side)
            corners = [
                Vector((side * 0.070, y + 0.022, 1.385)), over_shoulder(side * 0.088, 0.045), over_shoulder(side * 0.094, 0.005), over_shoulder(side * 0.098, -0.030),
                on_skin(side * 0.100, 1.385, True), on_skin(side * 0.108, 1.30, True), on_skin(side * 0.128, 1.235, True),
                under + Vector((side * 0.018, 0, 0)), on_skin(side * 0.115, 1.235, False), Vector((side * 0.085, y + 0.022, 1.275)),
            ]
            path = self.lifted(bent_line(corners, 9), 0.0185)
            self.rod(path, 0.0185, 0.5, self.even_weights(path), GOLD, flat=0.24)
        across = [on_skin(x, 1.315, True) + Vector((0, -0.008, 0)) for x in (-0.106, -0.07, -0.035, 0.002, 0.035, 0.07, 0.106)]
        self.rod(across, 0.0130, 0.5, self.even_weights(across), GOLD, flat=0.20)

    def add_stuck_feathers(self, head):
        """Small ones that came off and hang in his hair and on his tunic."""
        for x, y, z, way in ((0.62, -0.30, 0.62, (0.25, 0.9, -0.25)), (-0.30, 0.75, 0.60, (-0.5, 0.3, -0.8))):
            out = Vector((x, y, z)).normalized()
            self.feather(head.surface(out, 0.020), Vector(way), out, rng.uniform(0.08, 0.10), 0.013, WHITE, tip=GREY, weights=ONLY_HEAD)
        for x, z, way in ((0.05, 1.20, (0.7, -0.2, -1)), (-0.07, 1.12, (-0.5, -0.2, 0.8))):
            spot, normal, _, _ = self.person.skin_tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            self.feather(spot + normal * 0.026, Vector(way), normal, 0.075, 0.011, WHITE, tip=GREY, weights=self.person.bones_near(spot))


def make_wings(person, armature):
    wings = Wings(person)
    wings.add_harness()
    wings.add_stuck_feathers(Head(person))
    wings.add_wing(1, missing_long={4, 9, 10}, missing_short={5, 9})
    wings.add_wing(-1, missing_long={2, 3, 6, 9, 10, 11}, missing_short={3, 6, 7, 11, 12}, is_broken=True)
    finished = wings.part
    new_feathers = wings.add_new_feathers()
    add_wing_bones(armature, wings)
    return finished, wings.broken_rod, new_feathers


def make_whole_wings(person, armature):
    """For his father, who has made his own wings carefully: no feather is missing."""
    wings = Wings(person)
    wings.add_harness()
    for side in (1, -1):
        wings.add_wing(side, missing_long=set(), missing_short=set())
    add_wing_bones(armature, wings)
    return wings.part


def add_wing_bones(armature, wings):
    to_armature = armature.matrix_world.inverted()
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    for name, (place, parent) in wings.joints.items():  # parents come first
        bone = bones.new(f"mixamorig:{name}")
        bone.head, bone.tail = to_armature @ place, to_armature @ (place + Vector((0, 0, 0.1)))
        bone.parent = bones[f"mixamorig:{parent}"]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def dress_icarus(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    person = Woman(human)  # the class is called so, but it knows any body from MPFB
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [person.points[i].y for i in person.of("body") if abs(person.points[i].z - WAIST) < 0.02 and person.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    parts = [
        make_body(person, joints, HEM, WAIST, inside_tunic),
        make_face(person, brow_hairs=280, brow_width=0.0026, brow_arch=1.0, brow_height=0.0215, brow_drop=0.0010),
        make_curls(person), make_top(person, inside_tunic, WAIST), *make_wings(person, armature),
    ]
    finished = [part.finish(human, armature) for part in parts]
    skirt, belt = make_skirt(person.trunk_tree, center_y, human, armature, WAIST, HEM, loose=0.75)
    free_the_lap(armature, skirt, center_y)
    return [*finished, skirt, belt]


def free_the_lap(armature, skirt, center_y):
    """The cloth between the thighs gets its own bone: when he sits, it lies there and does not stand up."""
    points = [skirt.matrix_world @ v.co for v in skirt.data.vertices]
    front = min(point.y for point in points if point.z > WAIST - 0.03)
    to_armature = armature.matrix_world.inverted()
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    bone = bones.new("mixamorig:Lap")
    bone.head = to_armature @ Vector((0, front, WAIST - 0.03))
    bone.tail = to_armature @ Vector((0, front, WAIST - 0.13))
    bone.parent = bones["mixamorig:Hips"]
    bpy.ops.object.mode_set(mode="OBJECT")
    lap = skirt.vertex_groups.new(name="mixamorig:Lap")
    for i, point in enumerate(points):
        if point.y > center_y:
            continue
        share = smooth(0.11, 0.03, abs(point.x)) * smooth(WAIST - 0.03, WAIST - 0.10, point.z)
        for group in list(skirt.data.vertices[i].groups):
            skirt.vertex_groups[group.group].add([i], group.weight * (1 - share), "REPLACE")
        lap.add([i], share, "REPLACE")

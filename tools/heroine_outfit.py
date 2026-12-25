"""The heroine's skin, face, hair and clothes, cut to her own body.

Used by convert_heroine.py, runs inside Blender. Vertex colors mean the same as in hero_outfit.py, and also:
skin: alpha = 1 minus redness (lips, cheeks); eyes: red = 0 white, 0.5 iris, 1 black.
"""
import random
from math import acos, atan2, cos, exp, pi, sin

from hero_outfit import HAIR, TUNIC, Part, body_radius, make_skirt, smooth
from mathutils import Vector
from mathutils.bvhtree import BVHTree

EYES = 7 / 8
WAIST, HEM = 1.045, 0.50  # the hem reaches the knees
rng = random.Random(3)


class Woman:
    """The points of the MPFB body in its rest pose, with all its helper shapes (eyes, tights)."""

    def __init__(self, human):
        human.shape_key_add(name="mix", from_mix=True)
        self.points = [human.matrix_world @ p.co for p in human.data.shape_keys.key_blocks["mix"].data]
        self.names = {group.index: group.name for group in human.vertex_groups}
        self.groups = [{self.names[g.group]: g.weight for g in v.groups} for v in human.data.vertices]
        self.faces = [tuple(p.vertices) for p in human.data.polygons]
        self.skin = self.faces_of("body")
        self.normals = [Vector() for _ in self.points]
        for face in self.faces:
            a, b, c = (self.points[i] for i in face[:3])
            for i in face:
                self.normals[i] += (b - a).cross(c - a)
        for normal in self.normals:
            normal.normalize()
        self.skin_tree = self.tree(self.skin)
        self.trunk_tree = self.tree([f for f in self.skin if max(self.arm(i) for i in f) < 0.3])
        self.skull_tree = self.tree([f for f in self.skin if min(self.groups[i].get("ears", 0) for i in f) == 0])
        eye = self.of("helper-l-eye")
        self.eye = sum((self.points[i] for i in eye), Vector()) / len(eye)

    def of(self, group, least=0.0):
        return [i for i, groups in enumerate(self.groups) if groups.get(group, 0) > least]

    def faces_of(self, *groups):
        return [f for f in self.faces if all(any(g in self.groups[i] for g in groups) for i in f)]

    def tree(self, faces):
        return BVHTree.FromPolygons(self.points, faces)

    def bones(self, i):
        weights = {name.split(":")[1]: w for name, w in self.groups[i].items() if ":" in name and w > 0.001}
        total = sum(weights.values())  # MPFB does not always make it 1
        return {name: w / total for name, w in weights.items()}

    def arm(self, i):
        return sum(w for name, w in self.bones(i).items() if "Arm" in name or "Hand" in name)

    def bones_near(self, point):
        """The bone weights of the skin closest to this point."""
        spot, _, index, _ = self.skin_tree.find_nearest(point)
        weights = {}
        for i in self.skin[index]:
            near = 1 / ((self.points[i] - spot).length + 0.001)
            for name, w in self.bones(i).items():
                weights[name] = weights.get(name, 0) + w * near
        total = sum(weights.values())
        return {name: w / total for name, w in weights.items()}


# --- Skin and face ---

def near(point, spot, size):
    return exp(-((point - spot).length / size) ** 2)


def inside_top(p):
    """How far a point is inside the edges of the tunic's upper half: neckline, armholes and waist."""
    x = abs(p.x)
    neckline = 1.315 + 0.16 * smooth(0.040, 0.105, x)
    armhole = 0.132 + 0.25 * (1.32 - p.z) if p.z > 1.20 else 0.162 + 0.1 * (1.20 - p.z)
    return min(neckline - p.z, armhole - x, p.z - WAIST + 0.04)


def make_body(woman, joints):
    part = Part("body")
    top = max(woman.points[i].z for i in woman.of("body"))
    nose = min(
        (woman.points[i] for i in woman.of("body")
         if abs(woman.points[i].x) < 0.012 and 0 < woman.eye.z - woman.points[i].z < 0.06), key=lambda p: p.y,
    )
    cheek = woman.eye + Vector((woman.eye.x * 0.35, 0, -0.039))
    red_spots = [
        (cheek, 0.024, 0.16), (nose, 0.014, 0.12), (joints["LeftForeArm"], 0.05, 0.25),
        (joints["LeftLeg"], 0.07, 0.20), (joints["LeftHandMiddle1"], 0.05, 0.25), (joints["LeftToeBase"], 0.05, 0.2),
    ]

    def is_hidden(i):
        """Skin deep under the clothes is left out, so it can never show through."""
        p = woman.points[i]
        if woman.arm(i) > 0.2:
            return False
        return HEM + 0.08 < p.z < WAIST or (p.z >= WAIST and inside_top(p) > 0.025)

    copies = {}
    for face in woman.skin:
        if all(is_hidden(i) for i in face):
            continue
        for i in face:
            if i not in copies:
                p = woman.points[i]
                left = Vector((abs(p.x), p.y, p.z))
                red = min(sum(amount * near(left, spot, size) for spot, size, amount in red_spots), 0.4)
                red = max(red, 0.62 * woman.groups[i].get("lips", 0))
                copies[i] = part.add(p, (p.z / top, woman.arm(i), 0, 1 - red), woman.bones(i))
        part.faces.append(tuple(copies[i] for i in face))
    return part


def make_face(woman):
    """Eyes, upper lashes and eyebrows."""
    part = Part("face")
    head = {"Head": 1}
    for side in (1, -1):
        group = "helper-l-eye" if side > 0 else "helper-r-eye"
        ball = woman.of(group)
        copies = {i: part.add(woman.points[i], (0, 0.5, EYES, 0), head) for i in ball}
        part.faces += [tuple(copies[i] for i in f) for f in woman.faces_of(group)]
        center = sum((woman.points[i] for i in ball), Vector()) / len(ball)
        radius = max((woman.points[i] - center).length for i in ball)
        for size, tone, out in ((0.50, 0.5, 1.09), (0.24, 1.0, 1.17)):  # iris and pupil
            middle = part.add(center + Vector((0, -radius * out, 0)), (tone, 0.5, EYES, 0), head)
            rim = []
            for s in range(16):
                a = 2 * pi * s / 16
                way = Vector((sin(size) * cos(a), -cos(size), sin(size) * sin(a)))
                rim.append(part.add(center + way * radius * out, (tone, 0.5, EYES, 0), head))
            part.faces += [(middle, rim[s], rim[(s + 1) % 16]) for s in range(16)]

        for _ in range(110):  # an eyebrow of short hairs
            u = rng.random()
            x = center.x + side * (-0.017 + 0.041 * u)
            z = center.z + 0.019 + 0.006 * sin(u * 2.4) - 0.0035 * u + rng.uniform(-1, 1) * 0.0024 * (1 - u * 0.7)
            spot, normal, _, _ = woman.skin_tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            if not spot:
                continue
            way = Vector((side * 0.8, 0.12, 0.42 * (1 - u * 1.5)))
            way = (way - normal * way.dot(normal)).normalized()
            wide = normal.cross(way) * 0.0006
            root = spot + normal * 0.0025  # closer ones would flicker, the camera is far away
            tint = (0.1, 0.3, HAIR, 0)
            part.faces.append((
                part.add(root - wide, tint, head), part.add(root + wide, tint, head),
                part.add(root + way * 0.008 + normal * 0.0005, tint, head),
            ))
    for face in woman.faces_of(*(f"helper-{s}-eyelashes-{i}" for s in "lr" for i in (1, 2))):
        if min(woman.points[i].z for i in face) > woman.eye.z:
            part.faces.append(tuple(part.add(woman.points[i], (1, 0.5, EYES, 0), head) for i in face))
    return part


# --- Hair ---

def add_tube(part, centers, radius, sides, shade, weights):
    """A thick round lock. radius and weights are functions of how far along it is, from 0 to 1."""
    previous = None
    for k, center in enumerate(centers):
        t = k / (len(centers) - 1)
        along = (centers[min(k + 1, len(centers) - 1)] - centers[max(k - 1, 0)]).normalized()
        one = along.cross(Vector((1, 0.01, 0))).normalized()
        two = along.cross(one)
        ring = []
        for s in range(sides):
            a = 2 * pi * s / sides
            groove = 0.5 + 0.5 * cos(a * 4)  # thin grooves look like single hairs
            way = one * cos(a) + two * sin(a)
            ring.append(part.add(
                center + way * radius(t) * (0.90 + 0.10 * groove), (0.25 + 0.5 * groove, shade, HAIR, 0), weights(t),
            ))
        if previous:
            for s in range(sides):
                n = (s + 1) % sides
                part.faces.append((previous[s], previous[n], ring[n], ring[s]))
        previous = ring


def comb_back(part, woman):
    """Hair parted in the middle and combed back to the neck. Returns where it is tied."""
    scalp = {i for i in woman.of("scalp", 0.4)}
    points = [woman.points[i] for i in scalp]
    front_y, back_y = min(p.y for p in points), max(p.y for p in points)
    middle = Vector((0, (front_y + back_y) / 2, woman.eye.z - 0.01))
    widest = max(abs(p.x) for p in points if p.z > woman.eye.z + 0.046)
    tie = Vector((0, back_y - 0.010, woman.eye.z - 0.103))
    head = {"Head": 1}

    def surface(way, away):
        way = way.normalized()
        spot, _, _, distance = woman.skull_tree.ray_cast(middle + way * 0.5, -way)
        reach = min(0.5 - distance if spot else 0.09, widest / max(abs(way.x), 0.01))
        return middle + way * (reach + away)

    # A thin cap under the locks, so no skin shows through.
    copies = {}
    for face in woman.skin:
        center = sum((woman.points[i] for i in face), Vector()) / len(face)
        lowest = woman.eye.z + (0.072 if abs(center.x) < 0.02 else 0.092)  # of the hair above the face
        if not scalp.issuperset(face) or (center.y < middle.y - 0.015 and center.z < lowest):
            continue
        for i in face:
            if i not in copies:
                copies[i] = part.add(woman.points[i] + woman.normals[i] * 0.006, (0.12, 0.4, HAIR, 0), head)
        part.faces.append(tuple(copies[i] for i in face))

    hairline = min((p for p in points if abs(p.x) < 0.012), key=lambda p: p.y)
    start = atan2(hairline.z - middle.z, middle.y - hairline.y)
    locks, joints = 340, 14
    for n in range(locks):
        side = 1 if n % 2 else -1
        u = min(max((n // 2 + rng.random()) / (locks / 2), 0), 1)
        angle = start + 0.01 + u * (2.62 - start)
        a = surface(Vector((side * 0.006, -cos(angle), sin(angle))), 0.002)
        # The front locks hang over the temples, the last ones go straight back.
        over_ear = Vector((side, -0.62, 0.30)).lerp(Vector((side, -0.10, 0.42)), smooth(0, 0.3, u))
        over_ear = over_ear.lerp(Vector((side * 0.10, 1, 0.25)), smooth(0.15, 1.0, u))
        b = surface(over_ear, 0.004)
        c = tie + Vector((side * abs(rng.gauss(0, 0.008)), rng.gauss(0, 0.004), rng.gauss(0, 0.008)))
        pull = b * 2 - (a + c) * 0.5
        lift, width, shade = rng.uniform(0.012, 0.030), rng.uniform(0.0050, 0.0085), rng.random()
        wave, path = 5 * u + rng.uniform(-0.6, 0.6), []
        for k in range(joints):
            t = k / (joints - 1)
            p = a * (1 - t) ** 2 + pull * 2 * t * (1 - t) + c * t * t
            on_head = surface(p - middle, lift * smooth(-0.06, 0.30, t) + 0.004 * t * sin(t * 12 + wave))
            if t > 0.62 and (p - middle).length > (on_head - middle).length:
                on_head = on_head.lerp(p, smooth(0.62, 0.85, t))
            sway = 0.006 * sin(t * 12 + wave) * smooth(0.05, 0.3, t) * (1 - smooth(0.7, 0.95, t))
            path.append(on_head + Vector((0, 0.6, 0.8)) * sway)
        previous = None
        for k, p in enumerate(path):
            t = k / (joints - 1)
            along = (path[min(k + 1, joints - 1)] - path[max(k - 1, 0)]).normalized()
            out = (p - middle).normalized()
            across = along.cross(out).normalized() * (width * (1 - 0.5 * t) + 0.0004)
            tone = 0.60 * smooth(-0.02, 0.35, t) - 0.25 * smooth(0.6, 1, t)  # dark at the parting
            row = [
                part.add(p - across, (max(tone - 0.25, 0), shade, HAIR, 0), head),
                part.add(p + out * width * 0.5, (tone + 0.3, shade, HAIR, 0), head),
                part.add(p + across, (max(tone - 0.25, 0), shade, HAIR, 0), head),
            ]
            if previous:
                part.faces += [(previous[j], previous[j + 1], row[j + 1], row[j]) for j in (0, 1)]
            previous = row

    # A few loose curls in front of the ears.
    for side in (1, -1):
        for n in range(4):
            top = surface(Vector((side, -0.42 + 0.07 * n, 0.22)), 0.006)
            turn, long = rng.uniform(0, 6), rng.uniform(0.075, 0.120)
            path = [
                top + Vector((side * (0.004 * sin(turn + 9 * t) + 0.004), 0.006 * cos(turn + 9 * t), -long * t))
                for t in (k / 9 for k in range(10))
            ]
            add_tube(part, path, lambda t: 0.0030 * (1 - 0.7 * t), 5, 0.6, lambda t: head)
    return tie


def make_braid(woman):
    part = Part("hair")
    tie = comb_back(part, woman)
    length, joints = 0.35, 40
    for strand in range(3):
        path = []
        for k in range(joints):
            t = k / (joints - 1)
            a = 2 * pi * (t * 4.5 + strand / 3)
            thin = 1 - 0.5 * t
            y = 0.012 + 0.010 * sin(2 * a) * thin + 0.028 * smooth(0, 0.25, t)
            path.append(tie + Vector((sin(a) * 0.015 * thin, y, 0.012 - length * t)))
        add_tube(
            part, path, lambda t: 0.0135 * (1 - 0.5 * t) * (1 - 0.75 * smooth(0.92, 1, t)), 8, 0.3 + 0.2 * strand,
            lambda t: {"Head": 1 - 0.75 * smooth(0, 0.6, t), "Spine2": 0.75 * smooth(0, 0.6, t)},
        )
    return part


def make_bun(woman):
    """The hair is wound into a knot behind the head."""
    part = Part("short_hair")
    knot = comb_back(part, woman) + Vector((0, 0.022, 0.014))
    turns, joints = 4, 72
    path = []
    for k in range(joints):  # wound around a ball, from its edge to the middle of its back
        t = k / (joints - 1)
        tilt, a = acos(-0.35 + 1.32 * t), 2 * pi * turns * t
        path.append(knot + Vector((sin(tilt) * cos(a) * 0.033, cos(tilt) * 0.024, sin(tilt) * sin(a) * 0.033)))
    add_tube(part, path, lambda t: 0.0125 * (1 - 0.35 * t), 10, 0.45, lambda t: {"Head": 1})
    return part


# --- Tunic ---

def make_top(woman):
    """The upper half of the tunic. Like the hero's, its edges are cut out by the shader."""
    part = Part("tunic")
    faces = [
        f for f in woman.faces_of("helper-tights")
        if max(inside_top(woman.points[i]) for i in f) > -0.03 and abs(woman.points[f[0]].x) < 0.22
    ]
    # Every square is divided into 9, so there is enough cloth for folds.
    positions = {i: woman.points[i].copy() for f in faces for i in f}
    linked = {i: set() for i in positions}
    for f in faces:
        for i, n in zip(f, f[1:] + f[:1]):
            linked[i].add(n)
            linked[n].add(i)
    for _ in range(12):  # cloth goes straight over the chest and does not follow every curve
        moved = {
            i: sum((positions[n] for n in linked[i]), Vector()) / len(linked[i])
            for i in positions if positions[i].z < 1.265 and len(linked[i]) == 4
        }
        for i, p in moved.items():
            positions[i] = Vector(((p.x + positions[i].x) / 2, (p.y + positions[i].y) / 2, positions[i].z))
    detail, made = 3, {}

    def add(p):
        key = tuple(round(v, 5) for v in p)
        if key in made:
            return made[key]
        spot, normal, _, _ = woman.skin_tree.find_nearest(p)
        outward = Vector((p.x, p.y - spine_y, 0)).normalized()
        on_shoulder = smooth(1.21, 1.31, p.z)
        angle = atan2(p.y - spine_y, p.x)
        full = smooth(WAIST + 0.015, WAIST + 0.08, p.z) * (1 - on_shoulder)
        fold = sin(angle * 24 + 1.2 * sin(angle * 3)) * 0.5 + 0.5
        loose = p + outward * (0.006 + 0.020 * full + 0.008 * fold * full)
        if (loose - spot).dot(normal) < 0.007:
            loose += normal * (0.007 - (loose - spot).dot(normal))
        place = loose.lerp(spot + normal * 0.009, on_shoulder)
        edge = min(max(0.5 + inside_top(p) * 6, 0), 1)
        made[key] = part.add(place, (edge, 1 - 0.6 * full * (1 - fold), TUNIC, 0), woman.bones_near(p))
        return made[key]

    spine_y = sum(p.y for p in positions.values()) / len(positions)
    for f in faces:
        a, b, c, d = (positions[i] for i in f)
        grid = [
            [add(a.lerp(b, u / detail).lerp(d.lerp(c, u / detail), v / detail)) for u in range(detail + 1)]
            for v in range(detail + 1)
        ]
        for v in range(detail):
            for u in range(detail):
                part.faces.append((grid[v][u], grid[v][u + 1], grid[v + 1][u + 1], grid[v + 1][u]))
    return part


def dress(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    woman = Woman(human)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [
        woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1
    ]
    center_y = (min(around_waist) + max(around_waist)) / 2
    assert body_radius(woman.trunk_tree, center_y, WAIST, 0) > 0.05, "there is no waist here"
    parts = [make_body(woman, joints), make_face(woman), make_braid(woman), make_bun(woman), make_top(woman)]
    finished = [part.finish(human, armature) for part in parts]
    return finished + list(make_skirt(woman.trunk_tree, center_y, human, armature, WAIST, HEM, loose=0.72))

"""The heroine's skin, face, hair and clothes, cut to her own body.

Used by convert_heroine.py, runs inside Blender. Vertex colors mean the same as in hero_outfit.py, and also:
skin: alpha = 1 minus redness (lips, cheeks); eyes: red = 0 white, 0.5 iris, 1 black.
"""
import random
from math import atan2, cos, exp, pi, sin

from hero_outfit import HAIR, TUNIC, Part, body_radius, make_skirt, smooth
from mathutils import Vector
from mathutils.bvhtree import BVHTree

EYES = 7 / 8
WAIST, HEM = 1.075, 0.59  # the hem is just above the knees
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
        self.look_again()

    def look_again(self):
        """Learn everything that depends on where the points are."""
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


def make_body(woman, joints, hem, waist=WAIST, inside=inside_top):
    """inside: how far under the clothes a point above the waist is."""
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
        return hem + 0.08 < p.z < waist or (p.z >= waist and inside(p) > 0.025)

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


def soften_face(body, woman):
    """Light falls on the face as if it was rounder, so there are no hard shadows that make it look old."""
    middle = Vector((0, woman.eye.y + 0.075, woman.eye.z - 0.03))
    normals = []
    for vertex, normal in zip(body.data.vertices, body.data.vertex_normals):
        p, normal = vertex.co, normal.vector.copy()
        on_face = smooth(-0.02, 0.03, middle.y - p.y) * smooth(-0.105, -0.075, p.z - middle.z)
        normals.append(normal.lerp((p - middle).normalized(), 0.65 * on_face).normalized())
    body.data.normals_split_custom_set_from_vertices(normals)


def make_face(woman, name="face", brow_hairs=170, brow_width=0.0020, brow_arch=1.0, brow_height=0.0235, brow_drop=0.0030):
    """Eyes, upper lashes and eyebrows.

    brow_drop: how much lower the outer end of an eyebrow is. A big drop makes the face look sad.
    """
    part = Part(name)
    head = {"Head": 1}
    for side in (1, -1):
        group = "helper-l-eye" if side > 0 else "helper-r-eye"
        ball = woman.of(group)
        copies = {i: part.add(woman.points[i], (0, 0.5, EYES, 0), head) for i in ball}
        part.faces += [tuple(copies[i] for i in f) for f in woman.faces_of(group)]
        center = sum((woman.points[i] for i in ball), Vector()) / len(ball)
        radius = max((woman.points[i] - center).length for i in ball)
        # Iris, pupil and the reflection of the sky, which makes an eye look alive.
        for size, tone, out, up in ((0.50, 0.5, 1.09, 0), (0.24, 1.0, 1.17, 0), (0.10, 0.85, 1.22, 0.20)):
            aim = Vector((-up * 0.8, -1, up)).normalized()
            right = aim.cross(Vector((0, 0, 1))).normalized()
            middle = part.add(center + aim * radius * out, (tone, 1.0, EYES, 0), head)
            rim = []
            for s in range(16):
                a = 2 * pi * s / 16
                way = aim * cos(size) + (right * cos(a) + aim.cross(right) * sin(a)) * sin(size)
                rim.append(part.add(center + way * radius * out, (tone, 0.0, EYES, 0), head))
            part.faces += [(middle, rim[s], rim[(s + 1) % 16]) for s in range(16)]

        for _ in range(brow_hairs):  # an eyebrow of short hairs
            u = rng.random()
            x = center.x + side * (-0.017 + 0.041 * u)
            z = center.z + brow_height + brow_arch * 0.0035 * sin(u * 2.7) - brow_drop * u
            z += rng.uniform(-1, 1) * brow_width * (1 - u * 0.7)
            spot, normal, _, _ = woman.skin_tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            if not spot:
                continue
            way = Vector((side * 0.8, 0.12, 0.14 * (1 - u * 2.6)))
            way = (way - normal * way.dot(normal)).normalized()
            wide = normal.cross(way) * 0.0006
            root = spot + normal * 0.0035  # closer ones would flicker, the camera is far away
            tint = (0.3, 0.4, HAIR, 0)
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


class Head:
    """Where hair can be: the skull is felt from a point in its middle."""

    def __init__(self, woman):
        self.woman = woman
        self.scalp = {i for i in woman.of("scalp", 0.4)}
        points = [woman.points[i] for i in self.scalp]
        self.back = max(p.y for p in points)
        self.middle = Vector((0, (min(p.y for p in points) + self.back) / 2, woman.eye.z - 0.01))
        self.widest = max(abs(p.x) for p in points if p.z > woman.eye.z + 0.046)
        hairline = min((p for p in points if abs(p.x) < 0.012), key=lambda p: p.y)
        self.front = atan2(hairline.z - self.middle.z, self.middle.y - hairline.y)  # angle of the hairline

    def surface(self, way, away):
        """A point above the skull in this direction from its middle. The ears are not felt."""
        way = way.normalized()
        spot, _, _, distance = self.woman.skull_tree.ray_cast(self.middle + way * 0.5, -way)
        is_felt = spot and distance < 0.5  # farther = it went in where an ear was, and felt the other side
        reach = min(0.5 - distance if is_felt else 0.09, self.widest / max(abs(way.x), 0.01))
        return self.middle + way * (reach + away)

    def add_cap(self, part):
        """A thin layer under the locks, so no skin shows through."""
        woman, copies = self.woman, {}
        for face in woman.skin:
            center = sum((woman.points[i] for i in face), Vector()) / len(face)
            lowest = woman.eye.z + (0.066 if abs(center.x) < 0.02 else 0.088)  # of the hair above the face
            if not self.scalp.issuperset(face) or (center.y < self.middle.y - 0.015 and center.z < lowest):
                continue
            for i in face:
                if i not in copies:
                    copies[i] = part.add(woman.points[i] + woman.normals[i] * 0.005, (0.15, 0.4, HAIR, 0), {"Head": 1})
            part.faces.append(tuple(copies[i] for i in face))


def add_lock(part, path, out_from, width, shade, tone, weights):
    """A flat lock with a ridge in the middle. width, tone and weights are functions of t from 0 to 1."""
    previous = None
    for k, p in enumerate(path):
        t = k / (len(path) - 1)
        along = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        out = p - out_from
        out.z *= 1 - smooth(0.3, 0.6, t)  # lower down, "out" is away from the neck
        out.normalize()
        across = along.cross(out).normalized() * width(t)
        row = [
            part.add(p - across, (max(tone(t) - 0.22, 0), shade, HAIR, 0), weights(p)),
            part.add(p + out * width(t) * 0.5, (tone(t) + 0.25, shade, HAIR, 0), weights(p)),
            part.add(p + across, (max(tone(t) - 0.22, 0), shade, HAIR, 0), weights(p)),
        ]
        if previous:
            part.faces += [(previous[j], previous[j + 1], row[j + 1], row[j]) for j in (0, 1)]
        previous = row


def hangs_from(top, bottom):
    """Hair near the head moves with it, lower down it lies on the back."""
    def weights(p):
        share = 0.85 * smooth(0, 1, (top - p.z) / (top - bottom))
        return {"Head": 1 - share, "Spine2": share}
    return weights


def lies_on_back(woman, top, bottom):
    """Long hair: lower down it bends together with the back under it, also when she squats."""
    def weights(p):
        share = smooth(0, 0.8, (top - p.z) / (top - bottom))
        back = {name: w for name, w in woman.bones_near(p).items() if name.startswith("Spine")} or {"Spine2": 1}
        total = sum(back.values())
        return {"Head": 1 - share, **{name: share * w / total for name, w in back.items()}}
    return weights


def fall_in_front(woman, start, fall, bottom, x, away):
    """Where a lock is that falls beside the cheek and the neck, over the collarbone and on the chest.

    start: where it leaves the head. fall: from 0 there to 1 at the bottom. x: how far to the side it ends.
    """
    jaw, collarbone = woman.eye.z - 0.10, 1.33
    z = start.z + (bottom - start.z) * fall
    lying = smooth(jaw, collarbone, z)  # until the jaw it hangs straight down
    x = start.x + (x - start.x) * lying
    chest, _, _, _ = woman.skin_tree.ray_cast(Vector((x, -1, min(z, collarbone))), Vector((0, 1, 0)))
    return Vector((x, start.y + (chest.y - away - start.y) * lying, z))


def make_loose_hair(woman, end=1.15, in_front=0.24, locks=420):
    """Long wavy hair, parted in the middle. It frames the face and falls on the back.

    end: how low it reaches. in_front: which share of it falls on the chest.
    """
    part, head = Part("hair"), Head(woman)
    head.add_cap(part)
    chin = woman.eye.z - 0.105
    weights = lies_on_back(woman, chin + 0.03, end)
    joints = 22
    for n in range(locks):
        side = 1 if n % 2 else -1
        u = min(max((n // 2 + rng.random()) / (locks / 2), 0), 1)  # 0 = at the forehead, 1 = at the back
        start = head.front + 0.01 + u * (2.5 - head.front)
        root = Vector((side * 0.004, -cos(start), sin(start)))
        turn = 1.22 + 1.90 * u ** 0.8  # where it goes down: 0 = in front of the face, pi = behind
        down = Vector((side * sin(turn), -cos(turn), -0.32))
        lift, shade = rng.uniform(0.007, 0.018), rng.random()
        wave, long = rng.uniform(-0.9, 0.9) + 4 * u, rng.uniform(0, 0.07)
        chest_x = side * rng.uniform(0.066, 0.104)
        falls_in_front = u < in_front
        path, leaves = [], None
        for k in range(joints):
            t = k / (joints - 1)
            on_head = min(t / 0.42, 1)
            p = head.surface(root.normalized().slerp(down.normalized(), on_head), 0.002 + lift * smooth(-0.25, 0.35, on_head))
            if t > 0.42 and falls_in_front:
                leaves = leaves or p + Vector((side * 0.004, 0, 0))
                away = 0.012 + 0.014 * smooth(0, 0.08, 1.34 - p.z) + lift * 0.7
                p = fall_in_front(woman, leaves, (t - 0.42) / 0.58, end + long, chest_x, away)
            elif t > 0.42:
                fall = (t - 0.42) / 0.58
                a = turn + (2.05 + 1.05 * u - turn) * smooth(0, 0.55, fall)  # spreads on the back
                r = 0.088 + 0.030 * smooth(0.2, 0.7, fall) + lift * 0.6
                neck = Vector((0, head.middle.y + 0.012, 0))
                goal = neck + Vector((side * sin(a) * r, -cos(a) * r, p.z + (end + long - p.z) * fall))
                p = Vector((p.x, p.y, goal.z)).lerp(goal, smooth(0, 0.5, fall))
                spot, normal, _, _ = woman.trunk_tree.find_nearest(p)
                over = (p - spot).dot(normal)
                away = 0.014 + 0.018 * smooth(0, 0.08, 1.34 - p.z) + lift * 0.7  # lower down there is a tunic
                if p.z < chin and over < away:
                    p += normal * (away - over)
            sway = 0.012 * sin(t * 17 + wave) * smooth(0.25, 0.6, t)
            path.append(p + Vector((side * cos(turn) * sway * 0.5 + side * sway * 0.5, sin(turn) * sway, 0)))
        wide = rng.uniform(0.0065, 0.0100)
        add_lock(
            part, path, head.middle, lambda t: wide * (1 - 0.75 * smooth(0.75, 1, t)) + 0.0005, shade,
            lambda t: 0.25 + 0.4 * smooth(0, 0.2, t) - 0.12 * smooth(0.6, 1, t), weights,
        )
    return part


def make_ponytail(woman):
    """Hair combed up and tied high at the back."""
    part, head = Part("short_hair"), Head(woman)
    head.add_cap(part)
    up = Vector((0, 0.80, 0.62))
    tie = head.surface(up, 0.016)
    only_head = {"Head": 1}
    locks, joints = 380, 11
    for n in range(locks):
        a = 2 * pi * (n + rng.random()) / locks  # around the tie
        # The edge of the hair: high over the face, low behind the ears and on the neck.
        x, y = sin(a), -cos(a)
        forward = smooth(0.0, 0.75, -y)
        rise = -0.62 + (sin(head.front) / cos(head.front) + 0.62) * forward if y < 0 else -0.62
        ear = smooth(0.55, 0.95, abs(x)) * (1 - forward)
        root = Vector((x, y, rise + 0.30 * ear))
        first = 0 if n % 3 else rng.uniform(0.1, 0.5)  # some begin higher, so the hair looks thick
        lift, shade = rng.uniform(0.008, 0.020), rng.random()
        path = []
        for k in range(joints):
            t = first + (1 - first) * k / (joints - 1)
            p = head.surface(root.normalized().lerp(up.normalized(), t), 0.002 + lift * sin(pi * min(t * 1.2, 1) * 0.8))
            path.append(p.lerp(tie, smooth(0.80, 1, t)))
        wide = rng.uniform(0.006, 0.010)
        add_lock(
            part, path, head.middle, lambda t: wide * (1 - 0.6 * t), shade,
            lambda t: 0.35 + 0.3 * smooth(0, 0.3, t) - 0.3 * smooth(0.75, 1, t), lambda p: only_head,
        )
    ring = [tie + Vector((sin(a) * 0.016, 0.006 + cos(a) * 0.010, cos(a) * -0.013)) for a in (2 * pi * k / 14 for k in range(15))]
    add_tube(part, ring, lambda t: 0.0065, 6, 0.1, lambda t: only_head)

    end = 1.20
    weights = hangs_from(woman.eye.z - 0.06, end - 0.05)
    for n in range(110):
        a, r = rng.uniform(0, 2 * pi), rng.random() ** 0.5
        shade, wave, long = rng.random(), rng.uniform(-0.5, 0.5), rng.uniform(0, 0.09)
        path = []
        for k in range(20):
            t = k / 19
            thick = 0.012 + 0.024 * smooth(0, 0.35, t) - 0.018 * smooth(0.55, 1, t)
            y = 0.055 * sin(min(t * 2.6, 1) * pi / 2) - 0.030 * smooth(0.4, 1, t)
            z = 0.022 * sin(min(t * 5, 1) * pi) - (tie.z - end - long) * t ** 1.25
            sway = 0.012 * sin(t * 9 + wave) * smooth(0.1, 0.5, t)
            p = tie + Vector((cos(a) * r * thick + sway, y + sin(a) * r * thick, z))
            spot, normal, _, _ = woman.trunk_tree.find_nearest(p)
            over = (p - spot).dot(normal)
            path.append(p + normal * max(0.016 + 0.012 * r - over, 0) if t > 0.4 else p)
        wide = rng.uniform(0.005, 0.009)
        core = Vector((0, tie.y + 0.03, tie.z - 0.12))
        add_lock(
            part, path, core, lambda t: wide * (1 - 0.7 * smooth(0.7, 1, t)) + 0.0005, shade,
            lambda t: 0.40 + 0.2 * r, weights,
        )

    add_front_locks(part, head)
    return part


def add_front_locks(part, head):
    """The front hair is too short to be tied: it is parted and falls beside the face."""
    only_head = {"Head": 1}
    for n in range(56):
        side = 1 if n % 2 else -1
        u, shade = rng.random(), rng.random()
        start = head.front + 0.02 + 0.45 * u
        root = Vector((side * 0.015, -cos(start), sin(start))).normalized()
        turn = rng.uniform(1.12, 1.45)
        temple = Vector((side * sin(turn), -cos(turn), 0.10)).normalized()
        lift, long, wave = rng.uniform(0.010, 0.022), rng.uniform(0.045, 0.105), rng.uniform(-0.5, 0.5)
        path = []
        for k in range(14):
            t = k / 13
            p = head.surface(root.slerp(temple, min(t / 0.6, 1)), 0.003 + lift * sin(min(t / 0.6, 1) * pi * 0.75))
            fall = max(t - 0.6, 0) / 0.4
            path.append(p + Vector((side * 0.007 * sin(fall * 5 + wave) * fall, 0.004 * fall, -long * fall)))
        wide = rng.uniform(0.004, 0.007)
        add_lock(
            part, path, head.middle, lambda t: wide * (1 - 0.8 * smooth(0.6, 1, t)) + 0.0004, shade,
            lambda t: 0.3 + 0.35 * smooth(0, 0.3, t), lambda p: only_head,
        )


# --- Tunic ---

def make_top(woman, inside=inside_top, waist=WAIST, reach=0.22):
    """The upper half of the tunic. Like the hero's, its edges are cut out by the shader.

    inside: how far inside its edges a point is. reach: how far to the side it can go; sleeves need more.
    """
    part = Part("tunic")
    faces = [
        f for f in woman.faces_of("helper-tights")
        if max(inside(woman.points[i]) for i in f) > -0.03 and abs(woman.points[f[0]].x) < reach
    ]
    # Every square is divided into 9, so there is enough cloth for folds.
    positions = {i: woman.points[i].copy() for f in faces for i in f}
    linked = {i: set() for i in positions}
    for f in faces:
        for i, n in zip(f, f[1:] + f[:1]):
            linked[i].add(n)
            linked[n].add(i)
    for _ in range(5):  # cloth goes straight over the chest and does not follow every curve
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
        full = smooth(waist + 0.015, waist + 0.08, p.z) * (1 - on_shoulder)
        fold = sin(angle * 24 + 1.2 * sin(angle * 3)) * 0.5 + 0.5
        loose = p + outward * (0.005 + 0.007 * full + 0.007 * fold * full)
        if (loose - spot).dot(normal) < 0.007:
            loose += normal * (0.007 - (loose - spot).dot(normal))
        place = loose.lerp(spot + normal * 0.009, on_shoulder)
        edge = min(max(0.5 + inside(p) * 6, 0), 1)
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


def dress_woman(human, armature, make_hair, hem, **skirt):
    """Call in the rest pose. Returns all parts of the model, the body first.

    make_hair: a function that gets the woman and returns the parts of her hair, and whatever else covers the head.
    hem: height of the lower edge of the dress. skirt: see make_skirt.
    """
    woman = Woman(human)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [
        woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1
    ]
    center_y = (min(around_waist) + max(around_waist)) / 2
    assert body_radius(woman.trunk_tree, center_y, WAIST, 0) > 0.05, "there is no waist here"
    parts = [make_body(woman, joints, hem), make_face(woman), *make_hair(woman), make_top(woman)]
    finished = [part.finish(human, armature) for part in parts]
    soften_face(finished[0], woman)
    return finished + list(make_skirt(woman.trunk_tree, center_y, human, armature, WAIST, hem, **skirt))


def dress(human, armature):
    return dress_woman(
        human, armature, lambda woman: [make_loose_hair(woman), make_ponytail(woman)], HEM,
        loose=0.12, hips_at=0.50, flare=0.050,
    )

"""Polyphemus: one big eye with real lids, a long tangled beard, wild hair and clothes of sheepskin.

MPFB only knows people with two eyes. Both are cut out here together with the skin between them, the hole is closed
with smooth skin, and one eye is made in its middle.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
Vertex colors of the sheepskin mean the same as in heracles_outfit.py.
"""
import random
from math import atan2, cos, exp, pi, sin

import bpy
import numpy
from hero_outfit import HAIR, Part, body_radius, leg_weights, make_skirt, smooth
from heracles_outfit import FUR, beard_share, show_muscles
from heroine_outfit import EYES, Head, Woman, add_lock, lies_on_back, make_body
from mathutils import Vector

WAIST, HEM = 1.02, 0.50
ONLY_HEAD = {"Head": 1}
WOOL, DIRTY_WOOL, HIDE = 0.86, 0.70, 0.70  # tones, see heracles_outfit.py
HOLE_WIDE, HOLE_HIGH = 0.057, 0.038  # half of the skin that is made anew
EYE_WIDE, EYE_UP, EYE_DOWN = 0.0300, 0.0135, 0.0115  # from the middle of the eye to its corners and lids
BALL = 0.0305  # radius
CELL = 0.002  # tiles between the places where the face is felt
rng = random.Random(11)


# --- The eye ---

class OneEye:
    """The skin around the eye, felt from the front: how far back it is at every x and z."""

    def __init__(self, woman):
        self.woman = woman
        self.z = woman.eye.z + 0.006  # the middle of the hole and of the eye
        self.columns, self.rows = round(0.076 / CELL), round(0.056 / CELL)
        self.depth = self._felt_depth()
        front = self.skin(0, 0)
        self.ball = Vector((0, front + BALL - 0.0045, self.z))

    def is_cut(self, p):
        """Is this place of the old face replaced?"""
        return p.y < self.woman.eye.y + 0.05 and (p.x / HOLE_WIDE) ** 2 + ((p.z - self.z) / HOLE_HIGH) ** 2 < 1

    def _felt_depth(self):
        """The old face, and a smooth surface over the hole: it bends as little as possible, like a thin plate."""
        wide, high = 2 * self.columns + 1, 2 * self.rows + 1
        depth, unknown = numpy.zeros((high, wide)), {}
        for row in range(high):
            for column in range(wide):
                x, z = (column - self.columns) * CELL, (row - self.rows) * CELL
                spot, *_ = self.woman.skin_tree.ray_cast(Vector((x, -1, self.z + z)), Vector((0, 1, 0)))
                if (x / HOLE_WIDE) ** 2 + (z / HOLE_HIGH) ** 2 < 0.97 or not spot:
                    unknown[row, column] = len(unknown)
                else:
                    depth[row, column] = spot.y
        plate = {(0, 0): 20, (0, 1): -8, (1, 0): -8, (0, -1): -8, (-1, 0): -8, (1, 1): 2, (1, -1): 2, (-1, 1): 2,
                 (-1, -1): 2, (0, 2): 1, (2, 0): 1, (0, -2): 1, (-2, 0): 1}
        matrix, known = numpy.zeros((len(unknown), len(unknown))), numpy.zeros(len(unknown))
        for (row, column), i in unknown.items():
            for (down, aside), share in plate.items():
                place = min(max(row + down, 0), high - 1), min(max(column + aside, 0), wide - 1)
                if place in unknown:
                    matrix[i, unknown[place]] += share
                else:
                    known[i] -= share * depth[place]
        for (row, column), y in zip(unknown, numpy.linalg.solve(matrix, known)):
            depth[row, column] = y
        return depth

    def skin(self, x, z):
        """How far back the closed skin is. z is measured from the middle of the eye."""
        column, row = x / CELL + self.columns, z / CELL + self.rows
        c, r = min(max(int(column), 0), 2 * self.columns - 1), min(max(int(row), 0), 2 * self.rows - 1)
        a, b = column - c, row - r
        d = self.depth
        return (d[r, c] * (1 - a) + d[r, c + 1] * a) * (1 - b) + (d[r + 1, c] * (1 - a) + d[r + 1, c + 1] * a) * b

    @staticmethod
    def lid(a):
        """The edge of the lids in this direction: 0 = his left corner, pi / 2 = up."""
        x = cos(a)
        high = EYE_UP if sin(a) > 0 else EYE_DOWN
        return EYE_WIDE * x, high * sin(a) * (1 - 0.25 * abs(x) ** 3)

    def shaped(self, x, z):
        """The skin with a heavy brow over the eye, a hollow around it and the lids that lie on the ball."""
        inside = smooth(1.0, 0.72, ((x / HOLE_WIDE) ** 2 + (z / HOLE_HIGH) ** 2) ** 0.5)
        arch = 0.0215 - 5.0 * x * x  # the middle of the brow
        y = self.skin(x, z)
        y -= inside * 0.0085 * exp(-((z - arch) / 0.0075) ** 2) * smooth(0.050, 0.025, abs(x))
        y += inside * 0.0045 * exp(-((x / 0.036) ** 2 + (z / 0.0165) ** 2) ** 2)
        for crease in (0.0165, 0.0205):  # bags under the eye
            y += inside * 0.0012 * exp(-((z + crease - 7 * x * x) / 0.0013) ** 2) * smooth(0.030, 0.015, abs(x))
        fold = 0.0168 - 9 * x * x  # the upper lid comes out from under a fold
        y += inside * 0.0022 * exp(-((z - fold) / 0.0013) ** 2) * smooth(0.032, 0.020, abs(x))
        far = x * x + z * z
        cover = BALL + 0.0030
        if far < cover * cover:
            lid = self.ball.y - (cover * cover - far) ** 0.5
            soft = 0.0035  # the lids go over into the face without an edge
            share = min(max(0.5 + (y - lid) / (2 * soft), 0), 1)
            y = y + (lid - y) * share - soft * share * (1 - share)
        return y

    def cut(self):
        """Take the skin with the old eyes away. Remembers the edge of the hole, point by point around it."""
        woman = self.woman
        gone = [face for face in woman.skin if any(self.is_cut(woman.points[i]) for i in face)]
        away = set(gone)
        woman.skin = [face for face in woman.skin if face not in away]
        woman.skin_tree = woman.tree(woman.skin)  # hair still feels the whole skull
        lost, kept = ({(i, n) for face in faces for i, n in zip(face, face[1:] + face[:1])} for faces in (gone, woman.skin))
        after = {i: n for i, n in lost if (n, i) in kept}
        loops = []
        while after:
            loops.append([next(iter(after))])
            while (following := after.pop(loops[-1][-1])) != loops[-1][0]:
                loops[-1].append(following)
        self.edge = max(loops, key=len)  # the other one is deep inside, where the mouth is
        first = min(range(len(self.edge)), key=lambda k: self.angle(woman.points[self.edge[k]]))
        self.edge = self.edge[first:] + self.edge[:first]

    def angle(self, p):
        return atan2((p.z - self.z) / HOLE_HIGH, p.x / HOLE_WIDE)

    def add_skin(self, part, top):
        """Rings of skin from the edge of the lids to the hole in the old face. They are sewn to its own points."""
        sides, rings, grid = 96, 28, []
        for ring in range(-2, rings + 1):
            t = max(ring, 0) / rings
            row = []
            for s in range(sides):
                a = 2 * pi * s / sides - pi
                x, z = self.lid(a)
                share = 0.55 * t + 0.45 * t * t
                x, z = x + (HOLE_WIDE * 0.88 * cos(a) - x) * share, z + (HOLE_HIGH * 0.88 * sin(a) - z) * share
                p = Vector((x, self.shaped(x, z), self.z + z))
                if ring < 0:  # the thickness of the lids, down to the ball
                    way = (p - self.ball).normalized()
                    p = self.ball + way * (BALL + (0.0012 if ring == -1 else -0.002))
                red = 0.55 if ring < 0 else 0.30 * smooth(0.22, 0.0, t)
                row.append(part.add(p, (p.z / top, 0, 0, 1 - red), ONLY_HEAD))
            grid.append(row)
        for one, two in zip(grid, grid[1:]):
            part.faces += [(one[s], two[s], two[(s + 1) % sides], one[(s + 1) % sides]) for s in range(sides)]

        places = {tuple(p): k for k, p in enumerate(part.vertices)}
        edge, before = [], 0.0
        for i in self.edge:  # the angle always grows, but not evenly: the edge is like stairs
            a = self.angle(self.woman.points[i])
            before = max(before, a) if edge else a
            edge.append((before, places[tuple(self.woman.points[i])]))
        ring = [(self.angle(part.vertices[k]), k) for k in grid[-1]]
        ring.sort()
        i = j = 0
        while i < len(edge) or j < len(ring):  # go around both at once
            next_edge = edge[i + 1][0] if i + 1 < len(edge) else edge[0][0] + 2 * pi if i < len(edge) else 99
            next_ring = ring[j + 1][0] if j + 1 < len(ring) else ring[0][0] + 2 * pi if j < len(ring) else 99
            out, near = edge[i % len(edge)][1], ring[j % len(ring)][1]
            if next_edge < next_ring:
                i += 1
                part.faces.append((near, out, edge[i % len(edge)][1]))
            else:
                j += 1
                part.faces.append((near, out, ring[j % len(ring)][1]))


def smooth_seam(body, eye):
    """The light falls on the new skin and on the edge of the old one as if they had always been together."""
    step, normals = 0.003, []
    for vertex, normal in zip(body.data.vertices, body.data.vertex_normals):
        p, normal = vertex.co, normal.vector.copy()
        far = ((p.x / HOLE_WIDE) ** 2 + ((p.z - eye.z) / HOLE_HIGH) ** 2) ** 0.5
        if 0.65 < far < 1.5 and abs(p.x) < 0.070 and p.y < eye.ball.y + 0.03:
            x, z = p.x, p.z - eye.z
            slope = Vector((eye.shaped(x + step, z) - eye.shaped(x - step, z), -2 * step, eye.shaped(x, z + step) - eye.shaped(x, z - step)))
            share = smooth(0.65, 0.80, far) * smooth(1.5, 1.2, far)
            normal = normal.lerp(slope.normalized(), share).normalized()
        normals.append(normal)
    body.data.normals_split_custom_set_from_vertices(normals)


def make_eye(woman, eye):
    """The ball, lashes and one long eyebrow."""
    part = Part("face")
    sides, rings, rows = 40, 20, []
    for ring in range(rings + 1):
        b = pi * ring / rings * 0.62  # its back cannot be seen
        rows.append([
            part.add(eye.ball + Vector((sin(b) * cos(a), -cos(b), sin(b) * sin(a))) * BALL, (0, 0.5, EYES, 0), ONLY_HEAD)
            for a in (2 * pi * s / sides for s in range(sides))
        ])
    for one, two in zip(rows, rows[1:]):
        part.faces += [(one[s], two[s], two[(s + 1) % sides], one[(s + 1) % sides]) for s in range(sides)]
    for size, tone, out, aside, up in ((0.44, 0.5, 1.012, 0, 0), (0.19, 1.0, 1.020, 0, 0), (0.065, 0.85, 1.030, -0.16, 0.18)):
        aim = Vector((aside, -1, up)).normalized()
        right = aim.cross(Vector((0, 0, 1))).normalized()
        before = [part.add(eye.ball + aim * BALL * out, (tone, 1.0, EYES, 0), ONLY_HEAD)] * 32
        for ring in range(1, 6):
            tilt = size * ring / 5
            now = []
            for s in range(32):
                a = 2 * pi * s / 32
                way = aim * cos(tilt) + (right * cos(a) + aim.cross(right) * sin(a)) * sin(tilt)
                shade = 0.0 if ring == 5 else (0.45 + 0.55 * (1 - ring / 5)) * (0.75 + 0.25 * (s % 2))
                now.append(part.add(eye.ball + way * BALL * out, (tone, shade, EYES, 0), ONLY_HEAD))
            for s in range(32):
                n = (s + 1) % 32
                part.faces.append((before[s], now[s], now[n]) if ring == 1 else (before[s], now[s], now[n], before[n]))
            before = now

    for _ in range(150):  # lashes
        a = rng.uniform(0.12, 0.88) * pi if rng.random() < 0.75 else -rng.uniform(0.15, 0.85) * pi
        x, z = eye.lid(a)
        root = Vector((x, eye.shaped(x, z) + 0.0008, eye.z + z))
        way = Vector((x * 14 + rng.gauss(0, 0.15), -1.0, 0.75 if sin(a) > 0 else -0.7)).normalized()
        side = Vector((0.0005, 0, 0))
        long = rng.uniform(0.005, 0.008) if sin(a) > 0 else rng.uniform(0.003, 0.005)
        part.faces.append((part.add(root - side, (1, 0.5, EYES, 0), ONLY_HEAD), part.add(root + side, (1, 0.5, EYES, 0), ONLY_HEAD),
                           part.add(root + way * long, (1, 0.5, EYES, 0), ONLY_HEAD)))
    for _ in range(900):  # one bushy eyebrow over the whole face
        x = rng.uniform(-1, 1) * 0.044
        z = 0.0225 - 5.0 * x * x + rng.gauss(0, 0.0026)
        root = Vector((x, eye.shaped(x, z) - 0.0008, eye.z + z))
        aside = 1 if x > 0 else -1
        way = Vector((aside * (0.35 + 14 * abs(x)) + rng.gauss(0, 0.35), -0.75, 0.55 - 14 * abs(x) + rng.gauss(0, 0.25))).normalized()
        long, wide = rng.uniform(0.008, 0.017), way.cross(Vector((0, -1, 0))).normalized() * 0.0007
        tint, bend = (rng.uniform(0.15, 0.6), rng.random(), HAIR, 0), root + way * long * 0.6
        tip = root + way * long + Vector((aside * 0.002, 0, -0.003))
        a, b, c, d, e = (part.add(p, tint, ONLY_HEAD) for p in (root - wide, root + wide, bend + wide * 0.7, bend - wide * 0.7, tip))
        part.faces += [(a, b, c, d), (d, c, e)]
    return part


def close_eye(eye, top):
    """Both lids pressed together. The game shows this only while smoke stings his eye."""
    part, wide, high, rows = Part("closed_eye"), 36, 24, []
    cover = BALL + 0.0024
    for row in range(high + 1):
        now = []
        for column in range(wide + 1):
            a = pi * column / wide
            (x, upper), (_, lower) = eye.lid(a), eye.lid(-a)
            z = (lower + (upper - lower) * row / high) * 1.10
            x *= 1.03
            line = -0.0045 + 4.5 * x * x  # where the lids meet
            near = exp(-((z - line) / 0.0011) ** 2)
            crease = exp(-((z - line - 0.0075) / 0.0012) ** 2) * 0.4
            p = Vector((x, eye.ball.y - (cover * cover - x * x - z * z) ** 0.5 + 0.0016 * near + 0.0007 * crease, eye.z + z))
            now.append(part.add(p, (p.z / top, 0, 0, 1 - 0.20 - 0.55 * near), ONLY_HEAD))
        rows.append(now)
    for one, two in zip(rows, rows[1:]):
        part.faces += [(one[c], one[c + 1], two[c + 1], two[c]) for c in range(wide)]
    for _ in range(90):  # lashes along the line
        x = rng.uniform(-0.85, 0.85) * EYE_WIDE
        z = -0.0045 + 4.5 * x * x
        root = Vector((x, eye.ball.y - (cover * cover - x * x - z * z) ** 0.5, eye.z + z))
        way = Vector((x * 14 + rng.gauss(0, 0.2), -1.0, -0.8)).normalized() * rng.uniform(0.004, 0.007)
        side = Vector((0.0005, 0, 0))
        part.faces.append(tuple(part.add(p, (1, 0.5, EYES, 0), ONLY_HEAD) for p in (root - side, root + side, root + way)))
    return part


# --- Hair and beard ---

def make_wild_hair(woman):
    """Long tangled hair that nobody has ever combed."""
    part, head = Part("hair"), Head(woman)
    head.add_cap(part)
    part.faces = [face for face in part.faces if min(part.vertices[i].z for i in face) > woman.eye.z + 0.085
                  or min(part.vertices[i].y for i in face) > head.middle.y - 0.05]  # no corner of it on the forehead
    top, end = woman.eye.z - 0.05, 1.27
    weights = lies_on_back(woman, top, end)
    neck = Vector((0, head.middle.y + 0.012, 0))
    for _ in range(900):
        aside = rng.choice((1, -1))
        a = rng.uniform(1.15, pi) * aside  # where it goes down: 0 = in front of the face, pi = behind
        start = Vector((rng.gauss(0.14 * aside, 0.12), rng.uniform(-0.90, 0.45), 1)).normalized()
        down = Vector((sin(a), -cos(a), -0.30)).normalized()
        lift, shade, phase = 0.005 + 0.024 * rng.random() ** 1.5, rng.random(), rng.uniform(0, 2 * pi)
        long = rng.uniform(0.03, 0.24) * (0.45 + 0.55 * smooth(0.9, 2.0, abs(a)))
        path = []
        for k in range(16):
            t = k / 15
            on_head = min(t / 0.45, 1)
            p = head.surface(start.slerp(down, on_head), 0.004 + lift * smooth(0, 0.4, on_head))
            if t > 0.45:
                fall = (t - 0.45) / 0.55
                p = p + Vector((sin(a) * 0.030 * fall, -cos(a) * 0.022 * fall, -long * fall))
                spot, normal, _, _ = woman.trunk_tree.find_nearest(p)
                over = (p - spot).dot(normal)
                p += normal * max(0.012 + lift * 0.6 - over, 0)
            tangle = 0.013 * smooth(0.25, 0.65, t)
            path.append(p + Vector((sin(phase + 11 * t), cos(phase * 1.7 + 9 * t), 0.5 * sin(phase * 2.3 + 13 * t))) * tangle)
        wide = rng.uniform(0.0022, 0.0058)
        add_lock(part, path, neck + Vector((0, 0, path[-1].z)), lambda t: wide * (1 - 0.85 * smooth(0.55, 1, t)) + 0.0004,
                 shade, lambda t: 0.15 + 0.55 * t, weights)
    return part


def make_long_beard(woman):
    """It falls on his chest in tangled strands."""
    part, copies, places, areas = Part("beard"), {}, [], []
    for face in woman.skin:
        middle = sum((woman.points[i] for i in face), Vector()) / len(face)
        lips = max(woman.groups[i].get("lips", 0) for i in face)
        if beard_share(woman, middle) < 0.5 or lips > 0.3 or abs(middle.x) > 0.1:
            continue
        if beard_share(woman, middle) > 0.95:  # its edge is hidden under the locks
            for i in face:
                if i not in copies:
                    copies[i] = part.add(woman.points[i] + woman.normals[i] * 0.003, (0.12, 0.4, HAIR, 0), ONLY_HEAD)
            part.faces.append(tuple(copies[i] for i in face))
        a, b, c = (woman.points[i] for i in face[:3])
        places.append(face)
        areas.append((b - a).cross(c - a).length)
    mouth = woman.mouth
    for face in rng.choices(places, areas, k=950):
        shares = [rng.random() for _ in face]
        root = sum((woman.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        normal, shade, phase = woman.normals[face[0]], rng.random(), rng.uniform(0, 2 * pi)
        is_mustache = root.z > mouth.z + 0.002 and abs(root.x) < 0.032
        middle = smooth(0.070, 0.0, abs(root.x))
        aside = 1 if root.x > 0 else -1
        long = rng.uniform(0.045, 0.065) if is_mustache else rng.uniform(0.05, 0.10) + 0.13 * middle * rng.random() ** 0.6
        path = []
        for k in range(12):
            t = k / 11
            if is_mustache:  # around the mouth and then down
                p = root + Vector((aside * 0.034 * sin(min(t * 1.6, 1) * pi / 2), -0.008 * sin(pi * t), -long * t ** 1.6))
            else:
                p = root + Vector((root.x * 0.25 * t, -0.030 * sin(min(t * 1.5, 1) * pi / 2), -long * t))
            p += normal * (0.003 + 0.010 * sin(pi * min(t * 1.4, 1) * 0.7))
            spot, away, _, _ = woman.trunk_tree.find_nearest(p)
            p += away * max(0.007 + 0.012 * t * shade - (p - spot).dot(away), 0)
            path.append(p + Vector((sin(phase + 9 * t), 0.5 * cos(phase + 8 * t), 0)) * 0.0065 * t)
        wide = rng.uniform(0.0030, 0.0062)
        add_lock(part, path, Vector((0, woman.eye.y + 0.10, root.z)), lambda t: wide * (1 - 0.85 * smooth(0.5, 1, t)) + 0.0003,
                 shade, lambda t: 0.15 + 0.55 * t, lambda p: ONLY_HEAD)
    return part


# --- Sheepskin ---

class Fleece:
    """The bare side of a sheepskin and the locks of wool on it."""

    def __init__(self, woman):
        self.woman, self.part, self.spots = woman, Part("fleece"), []

    def point(self, place, tone, weights, shade=None):
        return self.part.add(place, (tone, rng.random() * 0.4 + 0.3 if shade is None else shade, FUR, 0), weights)

    def staple(self, root, normal, weights, tone):
        """A thick wavy lock of wool with a blunt end. Many of them together look like a dense fleece."""
        down = Vector((rng.gauss(0, 0.45), rng.gauss(0, 0.45), -0.8))
        way = (down - normal * down.dot(normal) * 0.9).normalized()
        side, phase, shade = normal.cross(way).normalized(), rng.uniform(0, 2 * pi), rng.random()
        long, thick, rise = rng.uniform(0.024, 0.046), rng.uniform(0.0045, 0.0085), rng.uniform(0.006, 0.015)
        rows = []
        for k in range(5):
            t = k / 4
            wave = side * sin(phase + 8 * t) * 0.0035 + normal * cos(phase + 8 * t) * 0.0025
            center = root + way * long * t + normal * rise * sin(pi * min(0.15 + t * 0.85, 1)) + wave
            half = thick * (0.55 + 0.45 * sin(pi * min(t + 0.25, 1))) * (1 - 0.45 * t * t)
            rows.append([
                self.point(center - side * half - normal * half * 0.5, tone - 0.16, weights, shade),
                self.point(center + normal * half * 0.55, tone + 0.05 + 0.06 * sin(phase + 8 * t), weights, shade),
                self.point(center + side * half - normal * half * 0.5, tone - 0.16, weights, shade),
            ])
        for one, two in zip(rows, rows[1:]):
            self.part.faces += [(one[j], one[j + 1], two[j + 1], two[j]) for j in (0, 1)]
        self.part.faces.append((rows[-1][0], rows[-1][1], rows[-1][2]))

    def add_kilt(self, center_y):
        """Around the hips, with an uneven edge. Each side follows its own leg."""
        tree, sides, rows = self.woman.trunk_tree, 120, 14
        heights = [WAIST - 0.04 * (i + 1) for i in range(8)]
        waist = [body_radius(tree, center_y, WAIST, 2 * pi * s / sides) for s in range(sides)]
        hips = [max(body_radius(tree, center_y, z, 2 * pi * s / sides) for z in heights) for s in range(sides)]

        def even(radii, s):
            near = [radii[(s + k) % sides] for k in range(-8, 9)]
            return max(sum(near) / len(near), radii[s])

        grid = []
        for row in range(rows):
            t, ring = row / (rows - 1), []
            for s in range(sides):
                a = 2 * pi * s / sides
                fold = sin(a * 7 + 1.3 * sin(a * 2)) * 0.012 * t
                r = even(waist, s) + (even(hips, s) - even(waist, s)) * smooth(0, 0.35, t) + 0.014 + 0.050 * t + fold
                edge = HEM + 0.035 * sin(a * 3 + 1) + 0.022 * sin(a * 8) + 0.012 * sin(a * 19)
                x = cos(a) * r
                p = Vector((x, center_y + sin(a) * r, WAIST + (edge - WAIST) * t))
                weights = leg_weights(x, 0.88 * smooth(0.05, 0.6, t))
                ring.append(self.point(p, HIDE, weights))
                self.spots.append((p, Vector((cos(a), sin(a), 0)), weights))
            grid.append(ring)
        for one, two in zip(grid, grid[1:]):
            self.part.faces += [(one[s], two[s], two[(s + 1) % sides], one[(s + 1) % sides]) for s in range(sides)]

    @staticmethod
    def inside(p):
        """How far a place is inside the skin that goes from his left shoulder to the right hip."""
        across = (p.x * 0.80 - (p.z - 1.24) * 0.60)  # from the line between them
        edge = 0.016 * sin(p.z * 31 + p.y * 9) + 0.010 * sin(p.z * 67 + p.x * 20)
        return min(0.125 + edge - abs(across - 0.012), p.z - WAIST + 0.04)

    def add_shoulder(self):
        woman, copies = self.woman, {}
        for face in woman.skin:
            middle = sum((woman.points[i] for i in face), Vector()) / len(face)
            if middle.z > 1.52 or max(woman.arm(i) for i in face) > 0.55 or self.inside(middle) < 0:
                continue
            for i in face:
                if i not in copies:
                    p = woman.points[i] + woman.normals[i] * 0.016
                    copies[i] = self.point(p, HIDE, woman.bones(i))
            self.part.faces.append(tuple(copies[i] for i in face))
            a, b, c = (woman.points[i] for i in face[:3])
            is_under_beard = abs(middle.x) < 0.075 and middle.y < 0 and middle.z > 1.44
            count = 0 if is_under_beard else (b - a).cross(c - a).length * 9000
            for _ in range(int(count + rng.random())):
                shares = [rng.random() for _ in face]
                p = sum((woman.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
                self.spots.append((p + woman.normals[face[0]] * 0.016, woman.normals[face[0]], woman.bones(face[0])))

    def add_wool(self, spots, count):
        for p, normal, weights in rng.choices(spots, k=count):
            dirt = smooth(0.80, 0.52, p.z)
            tone = WOOL + (DIRTY_WOOL - WOOL) * dirt + rng.gauss(0, 0.035)
            along = Vector([rng.gauss(0, 0.016) for _ in range(3)])
            self.staple(p + along - normal * along.dot(normal), normal, weights, tone)


def make_fleece(woman, center_y):
    fleece = Fleece(woman)
    fleece.add_kilt(center_y)
    fleece.add_wool(fleece.spots, 6800)
    fleece.spots = []
    fleece.add_shoulder()
    fleece.add_wool(fleece.spots, 4600)
    return fleece.part


def dress_polyphemus(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    woman = Woman(human)  # the class is called so, but it knows any body from MPFB
    show_muscles(woman, amount=0.35)
    mouth = [woman.points[i] for i in woman.of("lips", 0.5)]
    woman.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    eye = OneEye(woman)
    eye.cut()
    body = make_body(woman, joints, HEM, WAIST, lambda p: 0.0)
    top = max(p.z for p in body.vertices)
    eye.add_skin(body, top)
    parts = [body, make_eye(woman, eye), close_eye(eye, top), make_wild_hair(woman), make_long_beard(woman), make_fleece(woman, center_y)]
    finished = [part.finish(human, armature) for part in parts]
    smooth_seam(finished[0], eye)
    cloth, belt = make_skirt(woman.trunk_tree, center_y, human, armature, WAIST, HEM)
    bpy.data.objects.remove(cloth)  # he wears wool instead
    return [*finished, belt]

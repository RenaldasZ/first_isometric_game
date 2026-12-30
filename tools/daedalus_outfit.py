"""Daedalus: the father of Icarus, with the same curls, only grey, under the felt cap of a craftsman.

He wears a tunic that leaves the right arm free, like his son, and over it a leather apron. At his belt are a hammer and
the plumb line that he invented, and in the pocket of the apron there are chisels.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
Felt, wood and bronze are painted like the lion skin of Heracles: red = tone from black over brown and golden to white.
"""
import random
from math import cos, exp, pi, sin

from heracles_outfit import FUR, bent_line, make_beard
from hero_outfit import GOLD, Part, leg_weights, make_skirt, smooth
from heroine_outfit import Head, Woman, make_body, make_face, make_top
from icarus_outfit import inside_tunic, make_curls
from jewels import add_ball, add_cord, around_limb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

WAIST, HEM = 1.03, 0.58
ONLY_HEAD, ON_HIPS = {"Head": 1}, {"Hips": 1}
FELT, WOOD, BRONZE, DARK, LINEN = 0.31, 0.42, 0.66, 0.14, 0.86  # tones
RIM, CAP_TILT = 0.045, 0.045  # height of the rim over the middle of the head, and how much lower it is at the back
CAP_HEIGHT = 0.158  # from the middle of the head
POINTS = 33  # of one curl: 11 rows, 3 in each
rng = random.Random(23)


def rim_height(y, middle):
    """The rim of the cap at this place."""
    return middle.z + RIM + 0.012 - CAP_TILT * smooth(-0.10, 0.10, y - middle.y)


# --- Head ---

def make_curls_under_cap(person):
    """Only the curls that grow below the rim are left, and the rim bends them down."""
    part, head, under = make_curls(person, 1500), Head(person), Part("under")
    head.add_cap(under)  # the curls come after this thin layer, and each of them has POINTS points
    first, kept = len(under.vertices), set()
    for start in range(first, len(part.vertices), POINTS):
        lock, root = range(start, start + POINTS), part.vertices[start + 1]
        lowest = min(part.vertices[i].z for i in lock)  # one that grows behind the jaw would stick out from the neck
        if root.z > rim_height(root.y, head.middle) + 0.004 or lowest < head.middle.z - 0.090:
            continue
        kept.update(lock)
        for i in lock:
            p = part.vertices[i]
            over = p.z - (rim_height(p.y, head.middle) - 0.010)
            if over > 0:
                part.vertices[i] = p + Vector((0, 0, -1.3 * over))
    part.faces = [face for face in part.faces if all(i in kept or (i < first and part.vertices[i].z < rim_height(part.vertices[i].y, head.middle) + 0.01) for i in face)]
    used = sorted({i for face in part.faces for i in face})
    places = {i: k for k, i in enumerate(used)}
    part.faces = [tuple(places[i] for i in face) for face in part.faces]
    part.vertices, part.colors, part.weights = ([old[i] for i in used] for old in (part.vertices, part.colors, part.weights))
    return part


def make_cap(person):
    """A cone of thick felt with a round top and a rolled rim. It has been worn for many years."""
    part, head = Part("cap"), Head(person)
    middle, sides, rows = head.middle, 60, 22
    rings, spots = [], []
    for row in range(rows):
        t = row / (rows - 1)
        ring = []
        for s in range(sides):
            a = 2 * pi * s / sides
            way = Vector((sin(a), -cos(a), 0))
            foot = head.surface(Vector((way.x * 0.10, way.y * 0.10, RIM - 0.3 * CAP_TILT * (1 - cos(a)))), 0.021)
            wide = Vector((foot.x, foot.y - middle.y, 0)).length
            low = rim_height(foot.y, middle)
            top = middle.z + CAP_HEIGHT
            # It stands almost straight at the rim, and closes like the end of an egg.
            r = wide * (1 - t ** 2.4) ** 0.56 * (1 + 0.012 * sin(3 * a + 1) * sin(pi * t) + 0.010 * sin(5 * a + 9 * t))
            place = Vector((way.x * r, middle.y + way.y * r + 0.034 * t * t, low + (top - low) * t))
            place += way * 0.004 * sin(2 * a + 0.6) * sin(pi * t) + Vector((0, 0, -0.006 * exp(-((t - 0.8) / 0.12) ** 2) * (1 + sin(a * 2))))  # soft and a little pressed in
            on_skull = head.surface(place - middle, 0.014)
            if (place - middle).length < (on_skull - middle).length:
                place = on_skull
            tone = FELT + 0.05 * sin(7 * a + 4 * t) * sin(5 * t) - 0.10 * smooth(0.12, 0.0, t) + rng.gauss(0, 0.012)
            ring.append(part.add(place, (tone, rng.uniform(0.35, 0.65), FUR, 0), ONLY_HEAD))
            if row == 0:
                spots.append(place)
        rings.append(ring)
    for one, two in zip(rings, rings[1:]):
        part.faces += [(one[s], one[(s + 1) % sides], two[(s + 1) % sides], two[s]) for s in range(sides)]
    part.faces.append(tuple(rings[-1]))
    rim = [p + Vector((p.x, p.y - middle.y, 0)).normalized() * 0.002 for p in spots]
    add_cord(part, rim, lambda k: 0.0085 + 0.0010 * sin(k * 0.9), ONLY_HEAD, FUR, FELT - 0.06, is_round=True, sides=8)
    return part


# --- Leather and tools ---

class Tools:
    """What he wears over the tunic. Everything lies on the skirt or on the apron."""

    def __init__(self, person, joints, skirt, center_y):
        self.person, self.joints, self.center_y = person, joints, center_y
        self.apron, self.part = Part("apron"), Part("tools")
        self.over = self.tree_of([skirt.matrix_world @ v.co for v in skirt.data.vertices], [tuple(p.vertices) for p in skirt.data.polygons])

    @staticmethod
    def tree_of(places, faces):
        return BVHTree.FromPolygons(places, faces)

    def front(self, x, z):
        """How far the skirt reaches to the front."""
        spots = [self.over.ray_cast(Vector((x + a, -1, min(z + b, WAIST - 0.012))), Vector((0, 1, 0)))[0] for a in (-0.012, 0, 0.012) for b in (-0.015, 0, 0.015)]
        return min(spot.y for spot in spots if spot)

    @staticmethod
    def cloth_weights(x, z):
        """The same as of the skirt under it, see make_skirt."""
        return leg_weights(x, 0.88 * smooth(0.05, 0.6, (WAIST - z) / (WAIST - HEM)))

    def add_apron(self):
        """Thick leather from the belt to the knees, with a pocket."""
        columns, rows, low = 29, 26, HEM - 0.015
        lines, reach = [], {}
        for row in range(rows):
            t = row / (rows - 1)
            half = 0.118 + 0.022 * t
            for column in range(columns):
                u = 2 * column / (columns - 1) - 1
                z = WAIST + 0.004 + (low - WAIST) * t - 0.022 * (1 - u * u) * t + 0.03 * smooth(0.82, 1, abs(u)) * t
                y = self.front(u * half, max(z, HEM + 0.012)) - 0.010 - 0.004 * t
                reach[row, column] = min(y, reach.get((row - 1, column), y) + 0.001)
        for row in range(rows):
            t, line = row / (rows - 1), []
            half = 0.118 + 0.022 * t
            for column in range(columns):
                u = 2 * column / (columns - 1) - 1
                near = [reach[row, c] for c in range(max(column - 3, 0), min(column + 4, columns))]
                y = min(sum(near) / len(near), reach[row, column])
                z = WAIST + 0.004 + (low - WAIST) * t - 0.022 * (1 - u * u) * t + 0.03 * smooth(0.82, 1, abs(u)) * t
                worn = 0.03 * sin(u * 9 + 2) * sin(t * 11) + rng.gauss(0, 0.008) - 0.07 * smooth(0.86, 1.0, abs(u)) - 0.07 * smooth(0.95, 1.0, t)
                place = Vector((u * half, y - 0.004 * cos(u * 12) * t, z))
                line.append(self.apron.add(place, (0.33 + worn, 0.5, FUR, 0), self.cloth_weights(place.x, z)))
            lines.append(line)
        for one, two in zip(lines, lines[1:]):
            self.apron.faces += [(one[c], one[c + 1], two[c + 1], two[c]) for c in range(columns - 1)]
        self.on_apron = self.tree_of(self.apron.vertices, self.apron.faces)

    def lies(self, x, z, away):
        """A place on the apron."""
        spot = self.on_apron.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))[0]
        return Vector((x, (spot.y if spot else self.front(x, z)) - away, z))

    def add_pocket(self):
        """A row of narrow pockets with three chisels in them."""
        top, low, left, right = 0.905, 0.800, -0.062, 0.050
        grid = []
        for row in range(7):
            t, line = row / 6, []
            for column in range(17):
                u = column / 16
                x, z = left + (right - left) * u, top + (low - top) * t
                full = abs(sin(pi * u * 3)) * (1 - 0.6 * t)
                line.append(self.apron.add(self.lies(x, z, 0.005 + 0.016 * full), (0.27 - 0.05 * (row == 0) - 0.05 * (full < 0.2), 0.5, FUR, 0), self.cloth_weights(x, z)))
            grid.append(line)
        for one, two in zip(grid, grid[1:]):
            self.apron.faces += [(one[c], one[c + 1], two[c + 1], two[c]) for c in range(16)]
        for k, (long, thick) in enumerate(((0.070, 0.0085), (0.054, 0.0070), (0.082, 0.0062))):
            x = left + (right - left) * (k + 0.5) / 3
            on = self.cloth_weights(x, top)
            foot = self.lies(x, top - 0.02, 0.012)
            way = Vector((rng.uniform(-0.05, 0.05), -0.05, 1)).normalized()
            self.stick([foot, foot + way * (0.02 + long * 0.35)], thick * 0.62, BRONZE, on)
            self.stick([foot + way * (0.02 + long * (0.35 + 0.65 * n / 5)) for n in range(6)], lambda n, thick=thick: thick * (0.85 + 0.25 * sin(pi * n / 5)), WOOD + 0.05 * k, on)

    def stick(self, path, thick, tone, weights, sides=9):
        """With closed ends."""
        first = len(self.part.vertices)
        add_cord(self.part, path, thick, weights, FUR, tone, sides=sides)
        last = len(self.part.vertices)
        self.part.faces += [tuple(range(first, first + sides)), tuple(range(last - sides, last))]

    def beside(self, a, z, away):
        """A place on the skirt at this angle: 0 = to his left, -90 degrees = in front."""
        way = Vector((cos(a), sin(a), 0))
        spot = self.over.ray_cast(Vector((0, self.center_y, z)) + way * 0.6, -way)[0]
        return spot + way * away

    def add_hammer(self):
        """It hangs head up in a loop of the belt at his right side, a little behind, so it is not in the way of his hand."""
        a = pi - 0.62
        out = Vector((cos(a), sin(a), 0))
        aside = Vector((-out.y, out.x, 0))
        low, top = self.beside(a, 0.81, 0.022), self.beside(a, 1.005, 0.034)
        top.z = 1.050
        along = (top - low).normalized()
        path = [low.lerp(top, n / 9) for n in range(10)]
        self.stick(path, lambda n: 0.0105 + 0.0022 * smooth(4, 0, n), WOOD, ON_HIPS)
        center = top - along * 0.012
        for way, long, thick in ((1, 0.052, 0.0215), (-1, 0.046, 0.0185)):
            self.stick([center + aside * way * long * n / 4 for n in range(5)], lambda n, thick=thick: thick * (0.92 + 0.13 * (n > 2)), BRONZE - 0.05, ON_HIPS, 10)
        loop = [self.beside(a + 0.16, 1.00, 0.028), path[-2] + out * 0.017, self.beside(a - 0.16, 1.00, 0.028)]
        add_cord(self.part, bent_line(loop, 6), 0.0060, ON_HIPS, GOLD)

    def add_plumb_line(self):
        """A cord wound on a small board, and a heavy bronze drop."""
        a = -0.80
        out = Vector((cos(a), sin(a), 0))
        aside = Vector((-out.y, out.x, 0))
        board = self.beside(a, 0.955, 0.024)
        self.stick([board + aside * x for x in (-0.026, -0.012, 0, 0.012, 0.026)], lambda n: 0.0085, WOOD + 0.08, ON_HIPS)
        for n in range(9):
            middle = board + aside * (n - 4) * 0.0036
            ring = [middle + (out * cos(b) + Vector((0, 0, 1)) * sin(b)) * (0.0135 + 0.001 * (n % 2)) for b in (2 * pi * k / 12 for k in range(12))]
            add_cord(self.part, ring, 0.0022, ON_HIPS, FUR, LINEN, is_round=True, sides=5)
        add_cord(self.part, bent_line([self.beside(a, 1.01, 0.028), board + out * 0.012 + Vector((0, 0, 0.012))], 3), 0.0032, ON_HIPS, FUR, LINEN)
        foot = self.beside(a, 0.870, 0.026)
        add_cord(self.part, bent_line([board + out * 0.013, board.lerp(foot, 0.5) + out * 0.010, foot], 5), 0.0019, ON_HIPS, FUR, LINEN)
        add_ball(self.part, foot, 0.0062, ON_HIPS, FUR, BRONZE)
        drop = [foot + Vector((0, 0, -0.050 * n / 9)) for n in range(10)]
        self.stick(drop, lambda n: 0.0145 * (0.55 + 0.45 * smooth(0, 3, n)) * (1 - smooth(4, 9.3, n)) + 0.0008, BRONZE, ON_HIPS, 12)

    def add_wrist_straps(self):
        """Wide leather, because a craftsman needs strong wrists."""
        for side in ("Left", "Right"):
            start, end, rows = self.joints[f"{side}ForeArm"], self.joints[f"{side}Hand"], []
            for share, away in ((0.70, 0.002), (0.705, 0.0055), (0.78, 0.0060), (0.86, 0.0060), (0.925, 0.0055), (0.93, 0.002)):
                ring = around_limb(self.person.skin_tree, start, end, share, away)
                rows.append([self.apron.add(p, (0.27 - 0.06 * (share < 0.71 or share > 0.92), 0.5, FUR, 0), self.person.bones_near(p)) for p in ring])
            for one, two in zip(rows, rows[1:]):
                self.apron.faces += [(one[k], one[(k + 1) % len(one)], two[(k + 1) % len(one)], two[k]) for k in range(len(one))]
            for share in (0.76, 0.87):
                ring = around_limb(self.person.skin_tree, start, end, share, 0.0070)
                add_cord(self.apron, ring, 0.0028, lambda k, ring=ring: self.person.bones_near(ring[k]), FUR, DARK, is_round=True)


def dress_daedalus(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    person = Woman(human)  # the class is called so, but it knows any body from MPFB
    mouth = [person.points[i] for i in person.of("lips", 0.5)]
    person.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [person.points[i].y for i in person.of("body") if abs(person.points[i].z - WAIST) < 0.02 and person.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    skirt, belt = make_skirt(person.trunk_tree, center_y, human, armature, WAIST, HEM, loose=0.75)
    tools = Tools(person, joints, skirt, center_y)
    tools.add_apron()
    tools.add_pocket()
    tools.add_hammer()
    tools.add_plumb_line()
    tools.add_wrist_straps()
    parts = [
        make_body(person, joints, HEM, WAIST, lambda p: inside_tunic(p) if p.z < 1.20 else 0),  # from the side one can look under the strap
        make_face(person, brow_hairs=460, brow_width=0.0034, brow_arch=1.1, brow_height=0.0205, brow_drop=0.0030),
        make_curls_under_cap(person), make_beard(person), make_cap(person), make_top(person, inside_tunic, WAIST), tools.apron, tools.part,
    ]
    return [*(part.finish(human, armature) for part in parts), skirt, belt]

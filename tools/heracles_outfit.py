"""Heracles: a short curly beard, a leather skirt, and the skin of the Nemean lion.

The upper half of the lion's head lies on his own like a hood, the front legs are tied on his chest,
and the rest falls down his back.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.

Vertex colors of the lion skin: red = tone from black over brown and golden to white, see _CHARACTER in shaders.py,
green = random, blue = its material.
"""
import random
from math import cos, exp, pi, radians, sin

from hero_outfit import HAIR, Part, body_radius, make_skirt, smooth
from heroine_outfit import Head, Woman, add_lock, make_body, make_face
from mathutils import Vector
from new_heads import make_short_hair

FUR = 1.0  # material
BLACK, MANE, GOLD_FUR, PALE, WHITE = 0.0, 0.24, 0.62, 0.86, 1.0  # tones
WAIST, HEM = 1.03, 0.60
ONLY_HEAD = {"Head": 1}
rng = random.Random(5)


def make_hair_under_hood(woman):
    """Only the hair that can be seen from the front."""
    part, middle = make_short_hair(woman), Head(woman).middle
    part.faces = [face for face in part.faces if min(part.vertices[i].y for i in face) < middle.y + 0.02]
    used = sorted({i for face in part.faces for i in face})
    places = {i: k for k, i in enumerate(used)}
    part.faces = [tuple(places[i] for i in face) for face in part.faces]
    part.vertices, part.colors, part.weights = ([old[i] for i in used] for old in (part.vertices, part.colors, part.weights))
    return part


def show_muscles(woman, amount=0.6, rounds=14):
    """Everything that stands out stands out more, and every hollow is deeper. The head, hands and feet stay as they are."""
    linked = {}
    for face in woman.skin:
        for i, n in zip(face, face[1:] + face[:1]):
            linked.setdefault(i, set()).add(n)
            linked.setdefault(n, set()).add(i)
    flat = {i: woman.points[i].copy() for i in linked}
    for _ in range(rounds):
        flat = {i: (flat[i] + sum((flat[n] for n in near), Vector()) / len(near)) / 2 for i, near in linked.items()}
    for i in linked:
        bones = woman.bones(i)
        kept = sum(w for name, w in bones.items() if any(word in name for word in ("Hand", "Foot", "Toe", "Head", "Neck")))
        share = (1 - min(kept * 1.5, 1)) * smooth(0.10, 0.25, woman.points[i].z)
        woman.points[i] = woman.points[i] + (woman.points[i] - flat[i]) * amount * share
    woman.look_again()


# --- Beard ---

def beard_share(woman, p):
    """How thick his beard is at this place of the skin, from 0 to 1."""
    eye, mouth = woman.eye, woman.mouth
    top = mouth.z + 0.016 + 0.45 * max(abs(p.x) - 0.028, 0)  # higher at the ears than under the nose
    is_low = smooth(top + 0.006, top - 0.004, p.z)
    is_front = smooth(eye.y + 0.105, eye.y + 0.085, p.y)
    return is_low * is_front * smooth(mouth.z - 0.085, mouth.z - 0.060, p.z)


def make_beard(woman, count=800, long=1.0):
    """Short curls, longer on the chin. long: less than 1 = he has not shaved for a few weeks."""
    part, copies, places, areas = Part("beard"), {}, [], []
    for face in woman.skin:
        middle = sum((woman.points[i] for i in face), Vector()) / len(face)
        lips = max(woman.groups[i].get("lips", 0) for i in face)
        if beard_share(woman, middle) < 0.5 or lips > 0.3 or abs(middle.x) > 0.1:
            continue
        for i in face:
            if i not in copies:
                copies[i] = part.add(woman.points[i] + woman.normals[i] * 0.003, (0.15, 0.4, HAIR, 0), ONLY_HEAD)
        part.faces.append(tuple(copies[i] for i in face))
        a, b, c = (woman.points[i] for i in face[:3])
        places.append(face)
        areas.append((b - a).cross(c - a).length)
    for face in rng.choices(places, areas, k=count):
        shares = [rng.random() for _ in face]
        root = sum((woman.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        normal = woman.normals[face[0]]
        chin = smooth(0.055, 0.0, abs(root.x)) * smooth(woman.mouth.z - 0.012, woman.mouth.z - 0.035, root.z)
        is_mustache = root.z > woman.mouth.z + 0.002 and abs(root.x) < 0.030
        way = Vector((root.x * 6, -0.25, -1)) if not is_mustache else Vector((1.6 if root.x > 0 else -1.6, -0.2, -0.75))
        way += Vector([rng.gauss(0, 0.25) for _ in range(3)])
        way = (way - normal * way.dot(normal) * 0.8).normalized()
        reach = rng.uniform(0.020, 0.034) + 0.026 * chin
        if is_mustache:
            reach = rng.uniform(0.018, 0.028)
        side, phase = normal.cross(way).normalized(), rng.uniform(0, 2 * pi)
        path = []
        for k in range(5):
            t = k / 4
            curl = (side * cos(phase + 7 * t) + normal * sin(phase + 7 * t)) * 0.0035 * t
            path.append(root + normal * (0.002 + 0.010 * long * sin(pi * t * 0.7)) + way * reach * long * t + curl * long)
        wide = rng.uniform(0.0028, 0.0046) * (0.35 + 0.65 * long)
        add_lock(
            part, path, root - normal * 0.05, lambda t: wide * (1 - 0.8 * smooth(0.5, 1, t)) + 0.0003, rng.random(),
            lambda t: 0.25 + 0.4 * t, lambda p: ONLY_HEAD,
        )
    return part


# --- The lion ---

class LionSkin:
    """Collects the pieces of the skin into one part, and the tufts of fur on them."""

    def __init__(self, woman):
        self.woman, self.head, self.part = woman, Head(woman), Part("lion")
        self.middle = self.head.middle

    def point(self, place, tone, weights, shade=None):
        return self.part.add(place, (tone, rng.random() * 0.5 + 0.25 if shade is None else shade, FUR, 0), weights)

    def sheet(self, rows, is_round=False):
        """Join rows of points into a surface. is_round: the last point of a row is joined to the first one."""
        for one, two in zip(rows, rows[1:]):
            count = len(one)
            for k in range(count if is_round else count - 1):
                n = (k + 1) % count
                self.part.faces.append((one[k], one[n], two[n], two[k]))

    def tuft(self, root, normal, way, long, wide, tone, weights, curl=0.0):
        """A flat pointed lock that lies on the skin and rises a little."""
        way = (way - normal * way.dot(normal) * 0.85).normalized()
        side, shade, bend = normal.cross(way).normalized(), rng.random(), rng.uniform(-1, 1) * curl
        previous = None
        for k in range(3):
            t = k / 2
            p = root + way * long * t + normal * (0.003 + 0.20 * long * sin(pi * t * 0.75)) + side * bend * long * t * t
            half = wide * (1 - t ** 2.2) + 0.0003
            now = tone + (0.10 * t if tone > 0.1 else 0)
            row = [self.point(p - side * half, now - 0.05, weights, shade), self.point(p + normal * half * 0.5, now, weights, shade),
                   self.point(p + side * half, now - 0.05, weights, shade)]
            if previous:
                self.part.faces += [(previous[j], previous[j + 1], row[j + 1], row[j]) for j in (0, 1)]
            previous = row

    def cone(self, root, way, long, wide, tone, weights, bend=Vector()):
        """A tooth or a claw."""
        way = way.normalized()
        one = way.cross(Vector((0.3, 0.9, 0.2))).normalized()
        two = way.cross(one)
        rows = []
        for k in range(4):
            t = k / 3
            center = root + way * long * t + bend * t * t
            rows.append([
                self.point(center + (one * cos(a) + two * sin(a)) * wide * (1 - t * 0.95), tone, weights, 0.5)
                for a in (2 * pi * s / 7 for s in range(7))
            ])
        self.sheet(rows, is_round=True)

    # --- Its head ---

    # From the nose to the back: (y, half of the width, top, bottom), as distances from his eyes.
    SHAPE = (
        (-0.090, 0.020, 0.134, 0.108), (-0.086, 0.034, 0.143, 0.100), (-0.072, 0.046, 0.150, 0.095),
        (-0.050, 0.052, 0.157, 0.092), (-0.030, 0.051, 0.165, 0.091), (-0.012, 0.058, 0.178, 0.090),
        (0.006, 0.074, 0.193, 0.088), (0.030, 0.088, 0.201, 0.082), (0.065, 0.097, 0.202, 0.074),
        (0.105, 0.100, 0.192, 0.066), (0.150, 0.088, 0.160, 0.060),
    )

    def shape_at(self, y):
        for one, two in zip(self.SHAPE, self.SHAPE[1:]):
            if y <= two[0]:
                t = min(max((y - one[0]) / (two[0] - one[0]), 0), 1)
                return [a + (b - a) * t for a, b in zip(one[1:], two[1:])]
        return self.SHAPE[-1][1:]

    def add_head(self):
        """The upper half of the lion's head, without the lower jaw. His own forehead is under its teeth."""
        eye = self.woman.eye
        rows, sides, first, last = [], 90, self.SHAPE[0][0], self.SHAPE[-1][0]
        for row in range(60):
            y = first + (last - first) * (row / 59) ** 1.15
            wide, top, bottom = self.shape_at(y)
            ring, middle = [], bottom + (top - bottom) * 0.35
            for s in range(sides):
                a = 2 * pi * s / sides  # 0 = left side, pi / 2 = top
                x, z = cos(a), sin(a)
                x = abs(x) ** 0.85 * (1 if x > 0 else -1) * wide
                z = middle + (top - middle) * abs(z) ** 0.9 if z > 0 else middle - (middle - bottom) * abs(z) ** 0.6
                up = smooth(0.0, 0.6, sin(a))
                # The bridge of the nose, the lips, the brows and the hollows of the eyes.
                z += 0.006 * exp(-(x / 0.019) ** 4) * up * smooth(0.02, -0.02, y)
                z -= 0.005 * exp(-(x / 0.006) ** 2) * up * smooth(-0.02, 0.02, y)
                hollow = exp(-(((abs(x) - 0.040) / 0.014) ** 2 + ((y + 0.004) / 0.011) ** 2))
                brow = exp(-(((abs(x) - 0.042) / 0.020) ** 2 + ((y - 0.020) / 0.010) ** 2))
                z += up * (0.010 * brow - 0.009 * hollow)
                ring.append(self.point(Vector((x, eye.y + y, eye.z + z)), self.face_tone(x, y, sin(a)), ONLY_HEAD, 0.5))
            rows.append(ring)
        self.sheet(rows, is_round=True)
        self.part.faces.append(tuple(rows[0]))
        for side in (1, -1):
            self.add_ear(side)
            # The long teeth, and small ones between them.
            for x, y, long, wide in ((0.026, -0.068, 0.030, 0.0055), (0.010, -0.080, 0.010, 0.003), (0.017, -0.077, 0.011, 0.003),
                                     (0.036, -0.045, 0.014, 0.004), (0.041, -0.026, 0.012, 0.004)):
                bottom = self.shape_at(y)[2]
                self.cone(Vector((side * x, eye.y + y, eye.z + bottom + 0.004)), Vector((0, -0.1, -1)), long, wide, WHITE,
                          ONLY_HEAD, Vector((0, 0.004, 0)))

    @staticmethod
    def face_tone(x, y, up):
        """The colors of a lion's face."""
        tone = GOLD_FUR
        muzzle = smooth(-0.020, -0.045, y) * smooth(0.010, 0.022, abs(x))
        tone += (PALE - tone) * muzzle
        tone += (PALE - tone) * 0.7 * exp(-(((abs(x) - 0.038) / 0.022) ** 2 + ((y - 0.012) / 0.014) ** 2))
        if up > 0:
            almond = ((abs(x) - 0.040) / 0.017) ** 2 + ((y + 0.004 - 0.25 * (abs(x) - 0.040)) / 0.0065) ** 2
            if almond < 1.5:  # a black rim, an amber eye and a narrow pupil
                pupil = abs(abs(x) - 0.040) < 0.0032
                tone = 0.75 if almond < 0.75 and not pupil else BLACK
            tear = abs(abs(x) - 0.024 - 0.25 * (y + 0.010)) < 0.0035 and -0.034 < y < -0.006
            tone *= 0.45 if tear else 1  # the dark line from the eye to the nose
        if y < -0.074 and up > 0.25 and abs(x) < 0.013 + 0.55 * (-0.074 - y):
            tone = 0.06  # nose
        if y < -0.03 and 0.0 < up < 0.55 and abs(x) > 0.030 and sin(y * 900) * sin(up * 26) > 0.72:
            tone = 0.3  # where the whiskers grow
        if up < 0.02 and y < 0.0:
            tone = min(tone, 0.12)  # lips and gums
        return tone

    def add_ear(self, side):
        eye = self.woman.eye
        root = Vector((side * 0.084, eye.y + 0.066, eye.z + 0.166))
        out = Vector((side * 0.80, 0.16, 0.58)).normalized()
        front = Vector((side * 0.25, -0.95, 0.15))
        front = (front - out * front.dot(out)).normalized()
        across = out.cross(front)
        rows = []
        for row in range(7):  # a round cup; its inside is dark
            r = row / 6
            rows.append([
                self.point(
                    root + (out * (0.55 + sin(a)) + across * cos(a) * 1.15) * 0.023 * r - front * 0.013 * (1 - r * r),
                    0.16 + (GOLD_FUR - 0.16) * smooth(0.65, 0.95, r), ONLY_HEAD, 0.5,
                ) for a in (2 * pi * s / 18 for s in range(18))
            ])
        self.sheet(rows, is_round=True)
        for _ in range(130):
            a = rng.uniform(0, 2 * pi)
            way = out * sin(a) + across * cos(a)
            spot = root + (out * (0.55 + sin(a)) + across * cos(a) * 1.15) * 0.020
            self.tuft(spot, front, way, rng.uniform(0.006, 0.017), 0.0035, 0.50 + rng.gauss(0, 0.05), ONLY_HEAD)

    # --- Mane and back ---

    def outline(self, u):
        """The lowest height of the skin at this column, from -1 at the right edge to 1 at the left one."""
        leg = exp(-((abs(u) - 0.74) / 0.15) ** 2)
        return 0.66 - 0.20 * leg + 0.025 * sin(u * 23) - 0.03 * exp(-(u / 0.2) ** 2)

    def add_back(self):
        """Over the hood, the neck and the shoulders, and down to the knees."""
        woman, middle = self.woman, self.middle
        columns, dome, fall = 57, 16, 46
        sides = [2 * k / (columns - 1) - 1 for k in range(columns)]
        rows, spots = [], []
        for row in range(dome):
            t = row / (dome - 1)
            tilt = radians(62 + 118 * t)
            ring = []
            for u in sides:
                aside = radians(92 - 22 * smooth(0.1, 0.9, t)) * u
                way = Vector((sin(aside), -cos(aside) * cos(tilt), cos(aside) * sin(tilt)))
                p = self.head.surface(way, 0.030)
                ring.append(self.point(p, MANE, ONLY_HEAD))
                spots.append((p, way, ONLY_HEAD, 1.0, u))
            rows.append(ring)
        reach = [((p - middle).x ** 2 + (p - middle).y ** 2) ** 0.5 for p, *_ in spots[-columns:]]
        chin = woman.eye.z - 0.10
        for row in range(1, fall + 1):
            t = row / fall
            ring = []
            for column, u in enumerate(sides):
                z = middle.z + (self.outline(u) - middle.z) * t
                wide = 70 + 14 * smooth(1.52, 1.38, z) - 26 * smooth(1.30, 0.85, z)
                aside = radians(wide) * u
                near = max(body_radius(woman.trunk_tree, middle.y, z, pi / 2 - aside + k * 0.05) for k in range(-3, 4))
                wanted = near + 0.026 + 0.045 * smooth(1.10, 0.85, z)
                reach[column] = max(wanted, reach[column] - (0.0006 if z < 1.30 else 0.007))
                fold = sin(u * 9 + 0.8 * sin(u * 4)) * smooth(0.35, 0.8, t)
                r = reach[column] + 0.014 * fold
                p = Vector((sin(aside) * r, middle.y + cos(aside) * r, z))
                on_head, on_hips = smooth(chin - 0.10, chin + 0.03, z), smooth(1.20, 0.95, z)
                weights = {"Head": on_head, "Spine2": (1 - on_head) * (1 - on_hips), "Hips": (1 - on_head) * on_hips}
                mane = smooth(1.16, 1.34, z + 0.05 * sin(u * 11))
                ring.append(self.point(p, GOLD_FUR + (MANE - GOLD_FUR) * mane, weights))
                spots.append((p, Vector((sin(aside), cos(aside), 0.0)), weights, mane, u))
            rows.append(ring)
        self.sheet(rows)

        down = Vector((0, 0.12, -1))
        for p, normal, weights, mane, u in rng.choices(spots, [1.0 + 1.3 * mane for _, _, _, mane, _ in spots], k=4200):
            p = p + Vector([rng.gauss(0, 0.007) for _ in range(3)])
            way = down + Vector((rng.gauss(0, 0.22), 0, 0))
            if p.z > middle.z:  # on the head the mane goes back and to the sides
                way = Vector((normal.x * 0.9 + rng.gauss(0, 0.2), 0.8, -0.35))
            long = rng.uniform(0.030, 0.045) + mane * rng.uniform(0.035, 0.065)
            tone = GOLD_FUR + (MANE - GOLD_FUR) * mane + rng.gauss(0, 0.05)
            self.tuft(p, normal, way, long, rng.uniform(0.005, 0.008) + 0.004 * mane, tone, weights, curl=0.5 * mane)
        # The mane stands around the lion's face, and hangs beside his own.
        for _ in range(800):
            p, normal, weights, _, u = spots[rng.randrange(columns * 4)] if rng.random() < 0.6 else rng.choice(
                [s for s in spots[: columns * (dome + 14)] if abs(s[4]) > 0.86]
            )
            p = p + Vector([rng.gauss(0, 0.010) for _ in range(3)])
            way = normal * 0.45 + Vector((normal.x * 0.4 + rng.gauss(0, 0.25), 0.45, -0.25)) if p.z > middle.z + 0.03 else Vector(
                (normal.x * 0.5 + rng.gauss(0, 0.2), -0.12, -1)
            )
            tone = rng.choice((MANE - 0.08, MANE, MANE + 0.14))
            self.tuft(p, normal, way, rng.uniform(0.055, 0.095), rng.uniform(0.008, 0.012), tone, weights, curl=0.8)

    # --- Legs and tail ---

    def tube(self, path, radius, tone, flat=1.0, on_skin=False, fur=0):
        """radius: a function of how far along it is. flat: how thick it is, compared with its width."""
        rows, count = [], len(path)
        for k, center in enumerate(path):
            t = k / (count - 1)
            along = (path[min(k + 1, count - 1)] - path[max(k - 1, 0)]).normalized()
            high = self.woman.skin_tree.find_nearest(center)[1] if on_skin else Vector((0, 1, 0))
            high = (high - along * high.dot(along)).normalized()
            side = along.cross(high)
            weights = self.woman.bones_near(center)
            ring = []
            for s in range(12):
                a = 2 * pi * s / 12
                way = side * cos(a) + high * sin(a) * flat
                ring.append(self.point(center + way * radius(t), tone(t), weights))
            rows.append(ring)
            for _ in range(fur):
                a = rng.uniform(0, 2 * pi)
                way = side * cos(a) + high * sin(a) * flat
                spot = center.lerp(path[min(k + 1, count - 1)], rng.random())
                self.tuft(spot + way * radius(t), (side * cos(a) + high * sin(a)).normalized(),
                          along + Vector([rng.gauss(0, 0.2) for _ in range(3)]), rng.uniform(0.018, 0.030), 0.0040,
                          tone(t) + rng.gauss(0, 0.05), weights)
        self.sheet(rows, is_round=True)
        self.part.faces += [tuple(rows[0]), tuple(rows[-1])]

    def outside(self, p, away):
        """The same place, or the nearest one that is so far above his own skin."""
        spot, normal, _, _ = self.woman.skin_tree.find_nearest(p)
        return p + normal * max(away - (p - spot).dot(normal), 0)

    def on_chest(self, x, z, away):
        spot, normal, _, _ = self.woman.skin_tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
        return spot + normal * away

    def add_front_legs(self):
        """From behind the shoulders over the chest. They are tied there, and the paws hang down."""
        knot = self.on_chest(0, 1.275, 0.030)
        for side in (1, -1):
            shoulder = max(
                (p for p in self.woman.points[:13380] if abs(p.x - side * 0.115) < 0.012 and p.z < 1.52), key=lambda p: p.z
            )
            corners = [
                shoulder + Vector((side * 0.02, 0.055, 0.004)), shoulder + Vector((side * 0.012, 0.005, 0.026)),
                self.on_chest(side * 0.118, 1.415, 0.026), self.on_chest(side * 0.075, 1.345, 0.026), knot + Vector((side * 0.012, -0.004 * side, 0.004)),
                self.on_chest(-side * 0.030, 1.215, 0.034 + 0.006 * side), self.on_chest(-side * 0.046, 1.145, 0.030),
                self.on_chest(-side * 0.050, 1.095, 0.032),
            ]
            path = [self.outside(p, 0.022) for p in bent_line(corners, 6)]
            self.tube(
                path, lambda t: 0.036 - 0.014 * smooth(0.25, 0.60, t) + 0.016 * smooth(0.80, 0.95, t) - 0.012 * smooth(0.96, 1, t),
                lambda t: GOLD_FUR + 0.12 * smooth(0.7, 1, t), flat=0.62, on_skin=True, fur=30,
            )
            paw = path[-1]
            weights = self.woman.bones_near(paw)
            for k in range(4):
                x = (k - 1.5) * 0.0125
                self.cone(paw + Vector((x, -0.010, -0.002)), Vector((x * 6, -0.45, -1)), 0.018, 0.0042, WHITE, weights, Vector((0, 0.006, 0)))
        turn = [knot + Vector((cos(a) * 0.021, -0.012 + 0.004 * sin(2 * a), sin(a) * 0.030)) for a in (2 * pi * k / 16 for k in range(17))]
        self.tube(turn, lambda t: 0.016, lambda t: GOLD_FUR - 0.06, on_skin=True, fur=12)

    def add_tail(self):
        start = next(p for p in (Vector((0, y / 100, 0.78)) for y in range(60, 0, -1)) if self.is_near_back(p))
        path = bent_line([start + Vector((0, 0.0, 0.10)), start, start + Vector((0.02, 0.015, -0.14)), start + Vector((0.045, 0.02, -0.30)),
                          start + Vector((0.03, 0.03, -0.42))], 6)
        self.tube(path, lambda t: 0.014 - 0.005 * t, lambda t: GOLD_FUR, fur=10)
        for _ in range(70):
            p = path[-1 - rng.randrange(5)]
            self.tuft(p, Vector((rng.gauss(0, 1), rng.gauss(0, 1), 0)).normalized(), Vector((0, 0, -1)), rng.uniform(0.04, 0.08), 0.006, MANE - 0.08, {"Hips": 1})

    def is_near_back(self, p):
        return any(abs(v.x - p.x) < 0.02 and abs(v.z - p.z) < 0.02 and 0 < v.y < p.y + 0.02 and v.y > p.y - 0.01 for v in self.part.vertices)


def bent_line(corners, steps):
    """A smooth line through all the corners."""
    points = [corners[0] * 2 - corners[1], *corners, corners[-1] * 2 - corners[-2]]
    line = []
    for a, b, c, d in zip(points, points[1:], points[2:], points[3:]):
        for k in range(steps):
            t = k / steps
            line.append(((b * 2) + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) * 0.5)
    return [*line, corners[-1]]


def make_lion_skin(woman):
    skin = LionSkin(woman)
    skin.add_back()
    skin.add_head()
    skin.add_front_legs()
    skin.add_tail()
    return skin.part


def dress_heracles(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    woman = Woman(human)  # the class is called so, but it knows any body from MPFB
    show_muscles(woman)
    mouth = [woman.points[i] for i in woman.of("lips", 0.5)]
    woman.mouth = sum(mouth, Vector()) / len(mouth)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around_waist = [woman.points[i].y for i in woman.of("body") if abs(woman.points[i].z - WAIST) < 0.02 and woman.arm(i) < 0.1]
    center_y = (min(around_waist) + max(around_waist)) / 2
    parts = [
        make_body(woman, joints, HEM, WAIST, lambda p: 0.0),
        make_face(woman, brow_hairs=420, brow_width=0.0036, brow_arch=0.5, brow_height=0.0200, brow_drop=-0.0010),
        make_hair_under_hood(woman), make_beard(woman), make_lion_skin(woman),
    ]
    finished = [part.finish(human, armature) for part in parts]
    return finished + list(make_skirt(woman.trunk_tree, center_y, human, armature, WAIST, HEM))

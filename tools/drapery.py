"""The himation: one big piece of cloth, wrapped around the hips and thrown over the left shoulder.

Used by amphitrite_outfit.py and poseidon_outfit.py, runs inside Blender. x = to the left, y = backward, z = up, in map tiles.
"""
from math import cos, pi, sin

from hero_outfit import KNEE, Part, body_radius, leg_weights, smooth
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SIDES = 144


def tree_of(woman, *parts, shoulder_end=0.0):
    """The trunk together with the clothes that are already on it, so the next cloth lies over them. The head is left out.

    shoulder_end: how far to the side the shoulders belong to it too, for cloth that lies there.
    """
    def is_felt(i):
        bones = woman.bones(i)
        is_shoulder = abs(woman.points[i].x) < shoulder_end
        return (woman.arm(i) < 0.3 or is_shoulder) and bones.get("Head", 0) < 0.1 and bones.get("Neck", 0) < 0.6

    places, faces = list(woman.points), [f for f in woman.skin if all(is_felt(i) for i in f)]
    for part in parts:
        faces += [tuple(i + len(places) for i in face) for face in part.faces]
        places += part.vertices
    return BVHTree.FromPolygons(places, faces)


def even(values, k, reach=6):
    """Without the small steps, but never less than it was."""
    near = [values[(k + n) % len(values)] for n in range(-reach, reach + 1)]
    return max(sum(near) / len(near), values[k])


def straight(values):
    """Cloth is stretched between the places that stand out and does not go into the hollows between them."""
    last = len(values) - 1
    return [max([values[k]] + [
        values[i] + (values[j] - values[i]) * (k - i) / (j - i) for i in range(k) for j in range(k + 1, last + 1)
    ]) for k in range(last + 1)]


def make_wrap(tree, center_y, waist, hem, material, flare=0.05, rows=24, folds=15):
    """Around the hips and the legs. hem: a function that tells how low it is at an angle, 0 = at the left side.

    The folds go down and around, because all of the cloth is pulled up to the left hip.
    """
    part, turns = Part("skirt"), [2 * pi * s / SIDES for s in range(SIDES)]
    ends = [hem(a) for a in turns]
    even_rows = rows - 5
    downs = [k / even_rows * 0.94 for k in range(even_rows)] + [0.94, 0.955, 0.97, 0.985, 1.0]  # many near the golden stripe
    felt = [[body_radius(tree, center_y, waist + (end - waist) * k / 15, a) for k in range(16)] for end, a in zip(ends, turns)]
    for s, column in enumerate(felt):  # it hangs from the hips and does not follow the legs
        for k in range(1, 16):
            column[k] = max(column[k], column[k - 1] - 0.0006)
        felt[s] = straight(column)
    for t in downs:
        heights = [waist + (end - waist) * t for end in ends]
        k = min(int(t * 15), 14)
        reach = [column[k] + (column[k + 1] - column[k]) * (t * 15 - k) for column in felt]
        for s, a in enumerate(turns):
            z = heights[s]
            slant = a * folds + 5.0 * t * cos(a / 2) + 1.1 * sin(a * 3 + 1)
            fold = (0.5 + 0.5 * sin(slant)) ** 1.4
            small = 0.5 + 0.5 * sin(slant * 2.3 + 2)
            r = even(reach, s) + 0.010 + flare * t + (0.004 + 0.018 * smooth(0, 0.9, t)) * fold + 0.004 * small
            x = cos(a) * r
            height = (waist - z) / waist
            weights = leg_weights(x, 0.88 * smooth(0.05, 0.6, height), smooth(KNEE + 0.10, KNEE - 0.12, z))
            tone = max(1 - (z - ends[s]) / 0.24, 0)  # the shader paints the stripe between 0.90 and 0.96
            part.add(Vector((x, center_y + sin(a) * r, z)), (tone, 0.25 + 0.75 * fold, material, 0), weights)
    for row in range(rows - 1):
        for s in range(SIDES):
            a, b = row * SIDES + s, row * SIDES + (s + 1) % SIDES
            part.faces.append((a, a + SIDES, b + SIDES, b))
    return part


def add_roll(part, tree, center_y, waist, material, thick=0.021, tilt=0.018):
    """The upper edge of the cloth, twisted together around the waist. It is lower at the right side."""
    around, first = 16, len(part.vertices)
    reach = [body_radius(tree, center_y, waist, 2 * pi * s / SIDES) for s in range(SIDES)]
    for s in range(SIDES):
        a = 2 * pi * s / SIDES
        size = thick * (1 + 0.22 * sin(a * 2 + 0.6) + 0.10 * sin(a * 7))
        r = even(reach, s) + size * 0.55
        for k in range(around):
            b = 2 * pi * k / around
            groove = 0.5 + 0.5 * sin(b * 4 + a * 9 + 0.8 * sin(a * 3))
            out = size * (0.80 + 0.26 * groove)
            wide = r + cos(b) * out
            part.add(Vector((cos(a) * wide, center_y + sin(a) * wide, waist + tilt * cos(a) + sin(b) * out * 1.25)),
                     (0.4, 0.25 + 0.75 * groove, material, 0), {"Hips": 1})
    for s in range(SIDES):
        for k in range(around):
            a, b = first + s * around, first + (s + 1) % SIDES * around
            part.faces.append((a + k, b + k, b + (k + 1) % around, a + (k + 1) % around))


def make_sash(woman, tree, center_y, waist, material, front_end, name="cape", shoulder=0.112, wide=0.052, back_ends=(-0.165, 0.150)):
    """From the hips over the back to the left shoulder, and its end hangs down in front.

    front_end: how low that end is. shoulder: how far from the middle it lies there. wide: half of its width there.
    back_ends: from where to where it reaches at the waist behind her.
    """
    part, columns = Part(name), 33
    peak = max((tree.ray_cast(Vector((shoulder, y / 100, 1.7)), Vector((0, 0, -1)))[0] or Vector() for y in range(-6, 9)), key=lambda p: p.z)
    low = peak.z - 0.10  # the middle of the curve over the shoulder
    front, over, back = 30, 15, 28
    lines = {}

    def felt(x, z, tilt):
        """How far from the middle line of the shoulder the body reaches: tilt 0 = to the front, pi = to the back."""
        way = Vector((0, -cos(tilt), sin(tilt)))
        best = 0.0
        for aside in (-0.012, 0, 0.012):
            start = Vector((x + aside, peak.y, z))
            spot = tree.ray_cast(start + way * 0.5, -way, 0.5)[0]
            best = max(best, (spot - start).dot(way) if spot else 0.0)
        return best

    def add_row(key, points):
        lines[key] = points

    def across(u, t_back):
        """x of a column. On the back the cloth becomes wide and goes to the right hip."""
        spread = smooth(0, 0.9, t_back)
        left = shoulder + wide + (back_ends[1] - shoulder - wide) * spread
        right = shoulder - wide + (back_ends[0] - shoulder + wide) * t_back ** 0.8
        return right + (left - right) * (u * 0.5 + 0.5)

    sides = [2 * c / (columns - 1) - 1 for c in range(columns)]
    for k in range(over):
        tilt = pi * k / (over - 1)
        add_row(k, [(across(u, 0), low, tilt, felt(across(u, 0), low, tilt), 0.10) for u in sides])
    reach = [row[3] for row in lines[0]]
    for k in range(1, front + 1):
        t = k / front
        z = low + (front_end - low) * t
        reach = [max(felt(across(u, 0) - 0.012 * t, z, 0), old - 0.0012) for u, old in zip(sides, reach)]
        add_row(-k, [(across(u, 0) - 0.012 * t, z, 0, r, 0.10 + 0.9 * t) for u, r in zip(sides, reach)])
    reach = [row[3] for row in lines[over - 1]]
    for k in range(1, back + 1):
        t = k / back
        z = low + (waist - low) * t
        reach = [max(felt(across(u, t), z, pi), old - 0.0050) for u, old in zip(sides, reach)]
        add_row(over - 1 + k, [(across(u, t), z, pi, r, 0.10 + 0.6 * sin(pi * t)) for u, r in zip(sides, reach)])
    order = sorted(lines)

    def smoothed(key, c):
        """The arm begins suddenly under the edge of the cloth, but the cloth has no steps."""
        near = [lines[key + n][c][3] for n in range(-3, 4) if key + n in lines]
        return max(sum(near) / len(near), lines[key][c][3] - 0.004)

    for key in order:
        row = [(*point[:3], smoothed(key, c), point[4]) for c, point in enumerate(lines[key])]
        for c, (x, z, tilt, r, loose) in enumerate(row):
            near = [p[3] for p in row[max(c - 2, 0): c + 3]]
            fold = 0.5 + 0.5 * sin(sides[c] * 11 + 0.9 * sin(key * 0.12))
            r = max(sum(near) / len(near), r) + 0.016 + 0.016 * fold * loose + 0.004 * fold
            p = Vector((x, peak.y - cos(tilt) * r, z + sin(tilt) * r))
            weights = woman.bones_near(p) if p.z > waist + 0.03 else leg_weights(p.x, 0.88 * smooth(0.05, 0.6, (waist - p.z) / waist))
            end = 0.93 - 0.93 * smooth(0, 0.16, p.z - front_end) if key < 0 else 0.3
            edge = abs(sides[c])
            tone = max(end, 0.93 if edge > 0.93 else 0.3)  # a golden stripe along every edge
            part.add(p, (tone, 0.25 + 0.75 * fold, material, 0), weights)
    for row in range(len(order) - 1):
        for c in range(columns - 1):
            a = row * columns + c
            part.faces.append((a, a + 1, a + columns + 1, a + columns))
    return part

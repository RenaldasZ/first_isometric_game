"""Golden jewels for the people of Crete: beads, rings around an arm, and bands for a crown.

Used by minos_outfit.py and ariadne_outfit.py, runs inside Blender. x = to the left, y = backward, z = up, in map tiles.
"""
from math import cos, pi, sin

from hero_outfit import GOLD, Part
from mathutils import Vector


def add_ball(part, center, size, weights, material=GOLD, tone=0.5, sides=8):
    """size: how far it reaches to every side, one number for each direction."""
    size = Vector((size,) * 3) if isinstance(size, float) else size
    rings = []
    for r in range(sides // 2 + 1):
        up = pi * r / (sides // 2)
        rings.append([
            part.add(center + Vector((sin(up) * cos(a) * size.x, sin(up) * sin(a) * size.y, cos(up) * size.z)), (tone, 0.5, material, 0), weights)
            for a in (2 * pi * s / sides for s in range(sides))
        ])
    for one, two in zip(rings, rings[1:]):
        part.faces += [(one[s], one[(s + 1) % sides], two[(s + 1) % sides], two[s]) for s in range(sides)]


def add_cord(part, path, thick, weights, material=GOLD, tone=0.5, is_round=False, sides=6):
    """A wire through all these points. thick and weights: for all of it, or a function of the point's number."""
    rows, count = [], len(path)
    for k, center in enumerate(path):
        after = path[(k + 1) % count] if is_round else path[min(k + 1, count - 1)]
        along = (after - path[k - 1 if is_round else max(k - 1, 0)]).normalized()
        one = along.cross(Vector((0.13, 0.21, 1))).normalized()
        two = along.cross(one)
        size = thick(k) if callable(thick) else thick
        on = weights(k) if callable(weights) else weights
        rows.append([part.add(center + (one * cos(a) + two * sin(a)) * size, (tone, 0.5, material, 0), on)
                     for a in (2 * pi * s / sides for s in range(sides))])
    pairs = list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if is_round else [])
    for a, b in pairs:
        part.faces += [(a[s], a[(s + 1) % sides], b[(s + 1) % sides], b[s]) for s in range(sides)]


def around_limb(tree, start, end, share, away, points=24):
    """A ring of points around an arm. share: where between its two joints."""
    middle, along = start.lerp(end, share), (end - start).normalized()
    one = along.cross(Vector((0, 1, 0))).normalized()
    two = along.cross(one)
    ring = []
    for k in range(points):
        a = 2 * pi * k / points
        way = one * cos(a) + two * sin(a)
        spot, _, _, _ = tree.ray_cast(middle + way * 0.09, -way, 0.09)
        ring.append((spot or middle + way * 0.03) + way * away)
    return ring


def add_band(part, head, tilt, low, high, away, points=96):
    """A thin golden band around the head. low, high: heights of its edges at an angle, 0 = above the forehead.

    tilt: how much lower it is at the back.
    """
    rows = []
    for inner in (False, True):
        for edge in (low, high):
            row = []
            for k in range(points):
                a = 2 * pi * k / points
                way = Vector((sin(a), -cos(a), 0))
                base = head.middle.z + low(a) - tilt * (1 - cos(a)) / 2
                on_skull = head.surface(Vector((way.x, way.y, 0)) * 0.10 + Vector((0, 0, base - head.middle.z)), away)
                reach = Vector((on_skull.x, on_skull.y - head.middle.y, 0)).length - (0.0025 if inner else 0)
                row.append(part.add(
                    Vector((0, head.middle.y, base + edge(a) - low(a))) + way * reach, (0.5, 0.5, GOLD, 0), {"Head": 1}))
            rows.append(row)
    outside_low, outside_high, inside_low, inside_high = rows
    for one, two in ((outside_low, outside_high), (outside_high, inside_high), (inside_high, inside_low)):
        part.faces += [(one[k], one[(k + 1) % points], two[(k + 1) % points], two[k]) for k in range(points)]


def on_front(woman, x, z, away):
    spot, normal, _, _ = woman.skin_tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
    if not spot:  # beside the neck
        spot, normal, _, _ = woman.skin_tree.find_nearest(Vector((x, 0, z)))
    return spot + normal * away


def necklace(woman, wide, top, low, away, points=41):
    """A line that hangs from one side of the neck to the other over the chest."""
    line = []
    for k in range(points):
        u = 2 * k / (points - 1) - 1
        line.append(on_front(woman, u * wide, low + (top - low) * abs(u) ** 2.2, away))
    return line

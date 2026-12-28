"""Hair, beards and clothes. The game picks which parts each character wears.

Used by convert_hero.py, runs inside Blender.

Everything is built around the standing body in its rest pose: x = to the hero's left,
y = backward, z = up, in map tiles.

Vertex color of every part: red = how far along (hair: root to tip, cloth: top to bottom),
green = random or side position, blue = material number / 8 (see _CHARACTER in shaders.py),
alpha = how much it sways in the wind.
"""
import random
from math import atan2, cos, exp, pi, sin

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HAIR, CLOTH, CAPE, GOLD, TUNIC, VEIL = 1 / 8, 2 / 8, 3 / 8, 4 / 8, 5 / 8, 6 / 8
WAIST, HEM = 1.02, 0.56  # heights of the skirt
rng = random.Random(4)


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


class Part:
    """A new piece of the character that bends together with the body's bones."""

    def __init__(self, name):
        self.name = name
        self.vertices, self.faces, self.colors, self.weights = [], [], [], []

    def add(self, position, tint, weights):
        self.vertices.append(position)
        self.colors.append(tint)
        self.weights.append(weights)
        return len(self.vertices) - 1

    def finish(self, body, armature):
        to_body = body.matrix_world.inverted()
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([to_body @ v for v in self.vertices], [], self.faces)
        mesh.shade_smooth()
        layer = mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        for i, tint in enumerate(self.colors):
            layer.data[i].color = tint
        mesh.color_attributes.active_color = layer
        item = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(item)
        item.parent = body.parent
        item.matrix_parent_inverse = body.matrix_parent_inverse.copy()
        item.matrix_basis = body.matrix_basis.copy()
        for i, weights in enumerate(self.weights):
            for bone_name, weight in weights.items():
                full_name = f"mixamorig:{bone_name}"
                group = item.vertex_groups.get(full_name) or item.vertex_groups.new(name=full_name)
                group.add([i], weight, "REPLACE")
        item.modifiers.new("Armature", "ARMATURE").object = armature
        return item


# --- Hair and beard ---

def hairline(around):
    """The lowest height with hair; around is 0 at the face and pi at the back of the head."""
    if around < 1.0:
        return 1.700 - 0.012 * around
    if around < 1.75:
        return 1.688 - 0.05 * smooth(1.0, 1.75, around)  # above the ears
    return 1.638 - 0.09 * smooth(1.75, 2.3, around)


def beard_top(around):
    """The highest height with beard on the cheeks and in front of the ears."""
    return 1.568 + 0.075 * smooth(0.75, 1.35, around)


def add_lock(part, root, outward, down, length, width, curl):
    """One lock of hair: a flat tapered strip with a raised middle, slightly wavy."""
    side = outward.cross(down).normalized()
    joints, phase, shade = 6, rng.uniform(0, 2 * pi), rng.random()
    previous = None
    for i in range(joints):
        t = i / (joints - 1)
        wave = sin(phase + t * 5.5) * curl * t
        center = root + outward * (0.006 + length * 0.17 * sin(t * 2.2)) + down * length * t + side * wave
        half = width * (1 - t) ** 0.6 * (0.7 + 0.6 * t) + 0.0008
        row = [
            part.add(center - side * half, (t, shade, HAIR, 0), {"Head": 1}),
            part.add(center + outward * half * 0.8, (t, shade, HAIR, 0), {"Head": 1}),
            part.add(center + side * half, (t, shade, HAIR, 0), {"Head": 1}),
        ]
        if previous:
            for k in range(2):
                part.faces.append((previous[k], previous[k + 1], row[k + 1], row[k]))
        previous = row


def make_hair(name, wanted, size, points, normals, triangles, armature, body):
    """wanted: which kinds of hair to add, e.g. {"beard": number of locks}. size: 1 = long locks."""
    part = Part(name)
    head = [i for i, p in enumerate(points) if p.z > 1.47 and abs(p.x) < 0.13]
    crown = [points[i] for i in head if points[i].z > 1.60]
    middle_y = (min(p.y for p in crown) + max(p.y for p in crown)) / 2
    lips_y = min(points[i].y for i in head if 1.555 < points[i].z < 1.575)

    def kind(p):
        around = abs(atan2(p.x, -(p.y - middle_y)))
        if p.z > hairline(around):
            return "hair"
        if around < 1.35 and 1.500 < p.z < beard_top(around):
            is_lip = abs(p.x) < 0.024 and 1.560 < p.z < 1.575 and p.y < lips_y + 0.02
            return None if is_lip else "beard"
        if abs(p.x) < 0.032 and 1.575 < p.z < 1.588 and around < 0.6:
            return "mustache"
        return None

    # A thin cap under the locks, so no skin shows through.
    spots = {"hair": [], "beard": [], "mustache": []}
    copies = {}
    allowed = set(head)
    for a, b, c in triangles:
        if not (a in allowed and b in allowed and c in allowed):
            continue
        center = (points[a] + points[b] + points[c]) / 3
        found = kind(center)
        if found not in wanted:
            continue
        area = (points[b] - points[a]).cross(points[c] - points[a]).length
        spots[found].append((center, normals[a], area))
        face = []
        for i in (a, b, c):
            if i not in copies:
                thick = 0.010 if found == "hair" else 0.004
                copies[i] = part.add(points[i] + normals[i] * thick, (0.15, 0.4, HAIR, 0), {"Head": 1})
            face.append(copies[i])
        part.faces.append(face)

    for found, count in wanted.items():
        areas = [area for _, _, area in spots[found]]
        for center, normal, _ in rng.choices(spots[found], areas, k=count):
            if found == "hair":
                # Combed back from the forehead and down at the sides.
                wish = Vector((center.x * 2.5, 0.55, -0.75 - (1.75 - center.z) * 4))
                length, width, curl = rng.uniform(0.055, 0.105), 0.0095, 0.009
            elif found == "beard":
                wish = Vector((-center.x * 1.5, -0.32, -1))
                front = 1 - min(abs(center.x) / 0.07, 1)
                length, width, curl = rng.uniform(0.035, 0.055) + 0.055 * front, 0.0075, 0.007
            else:
                wish = Vector((3 if center.x > 0 else -3, -0.1, -1.6))
                length, width, curl = rng.uniform(0.03, 0.045), 0.0045, 0.002
            wish += Vector([rng.gauss(0, 0.14) for _ in range(3)])
            down = (wish - normal * wish.dot(normal)).normalized()
            if found == "beard":
                down = (down + Vector((0, -0.1, -0.8))).normalized()
            add_lock(part, center, normal, down, length * size, width, curl * size)
    return part.finish(body, armature)


# --- Clothes ---

def body_radius(tree, center_y, height, angle):
    """How far the body reaches from its middle in this direction."""
    way = Vector((cos(angle), sin(angle), 0))
    start = Vector((0, center_y, height)) + way * 0.6
    hit = tree.ray_cast(start, -way, 0.6)
    return 0.6 - hit[3] if hit[0] else 0.0


KNEE = 0.47  # height, in map tiles


def leg_weights(x, share, shins=0.0):
    """share: how much of the movement comes from the legs instead of the hips. shins: how much of that from below the knee."""
    left = smooth(-0.09, 0.09, x)
    weights = {"Hips": 1 - share}
    for side, part in (("Left", left), ("Right", 1 - left)):
        weights[f"{side}UpLeg"] = share * part * (1 - shins)
        if shins:
            weights[f"{side}Leg"] = share * part * shins
    return weights


def make_skirt(tree, center_y, body, armature, top=WAIST, bottom=HEM, loose=1.0, hips_at=0.22, flare=0.0):
    """A pleated Greek skirt. Each side follows its own leg.

    loose: less than 1 = less cloth. hips_at: how far down it becomes as wide as the hips, from 0 to 1.
    flare: how much wider the lower edge is than the hips.
    """
    part = Part("skirt")
    is_long = bottom < KNEE - 0.2  # then it has to bend together with the knees
    sides, rows, pleats = 132, 20 if is_long else 13, 22
    hip_heights = [top - 0.04 * (i + 1) for i in range(7)]
    waist = [body_radius(tree, center_y, top, 2 * pi * s / sides) for s in range(sides)]
    hips = [
        max(body_radius(tree, center_y, z, 2 * pi * s / sides) for z in hip_heights)
        for s in range(sides)
    ]

    def even(radii, s):
        near = [radii[(s + k) % sides] for k in range(-7, 8)]
        return max(sum(near) / len(near), radii[s])

    for row in range(rows):
        t = row / (rows - 1)
        for s in range(sides):
            angle = 2 * pi * s / sides
            fold = sin(angle * pleats + 0.8 * sin(angle * 3)) * 0.5 + 0.5
            wide = even(waist, s) + (even(hips, s) - even(waist, s)) * smooth(0, hips_at, t)
            r = wide + 0.012 + (0.020 * smooth(0, 0.2, t) + 0.025 * t + fold * (0.004 + 0.024 * t)) * loose
            r += flare * t
            z = top + (bottom - top) * t + 0.012 * sin(angle * 2 + 1) * t
            x = cos(angle) * r
            part.add(
                Vector((x, center_y + sin(angle) * r, z)), (t, fold, CLOTH, 0),
                leg_weights(x, 0.88 * smooth(0.05, 0.6, t), smooth(KNEE + 0.10, KNEE - 0.12, z) if is_long else 0.0),
            )
    for row in range(rows - 1):
        for s in range(sides):
            a, b = row * sides + s, row * sides + (s + 1) % sides
            part.faces.append((a, a + sides, b + sides, b))
    skirt = part.finish(body, armature)

    belt = Part("belt")
    profile = [(0.010, -0.026), (0.026, -0.022), (0.030, 0), (0.026, 0.022), (0.010, 0.026)]
    for grow, up in profile:
        for s in range(sides):
            angle = 2 * pi * s / sides
            buckle = 0.012 * exp(-((angle - 1.5 * pi) / 0.16) ** 2)
            r = even(waist, s) + grow + buckle
            belt.add(
                Vector((cos(angle) * r, center_y + sin(angle) * r, top - 0.005 + up * (1 + buckle * 50))),
                (0.5, 0.5, GOLD, 0), {"Hips": 1},
            )
    for row in range(len(profile) - 1):
        for s in range(sides):
            a, b = row * sides + s, row * sides + (s + 1) % sides
            belt.faces.append((a, b, b + sides, a + sides))
    return skirt, belt.finish(body, armature)


def make_tunic(points, normals, triangles, arm_share, body, armature):
    """The upper half of a workman's tunic: covers the body, but leaves the right shoulder bare.

    Red says how far a point is inside the edge: the shader cuts the cloth off where it is below 0.5.
    """
    part = Part("tunic")
    bone_names = {group.index: group.name.split(":")[-1] for group in body.vertex_groups}
    copies = {}

    def inside(p, arm):
        neckline = 1.345 + p.x * 0.95 if p.x < 0.10 else 1.6
        return min(neckline - p.z, (0.45 - arm) * 0.12, p.z - WAIST + 0.05)

    for triangle in triangles:
        if max(inside(points[i], arm_share[i].color[1]) for i in triangle) < -0.01:
            continue
        face = []
        for i in triangle:
            if i not in copies:
                p = points[i]
                loose = 0.011 + 0.012 * (1 - smooth(1.06, 1.25, p.z)) + 0.004 * sin(p.x * 70 + p.z * 25)
                loose *= 0.25 + 0.75 * smooth(WAIST + 0.015, WAIST + 0.07, p.z)  # tight under the belt
                edge = min(max(0.5 + inside(p, arm_share[i].color[1]) * 6, 0), 1)
                weights = {
                    bone_names[g.group]: g.weight for g in body.data.vertices[i].groups if g.weight > 0.001
                }
                copies[i] = part.add(p + normals[i] * loose, (edge, 1, TUNIC, 0), weights)
            face.append(copies[i])
        part.faces.append(face)
    return part.finish(body, armature)


def make_cape(tree, whole_tree, body, armature):
    """Starts at the pins on the chest, goes over the shoulders and hangs down the back."""
    part = Part("cape")
    columns, rows, shoulder_rows = 41, 26, 7
    top, bottom = 1.475, 0.36

    def back(x, z):
        hit = tree.ray_cast(Vector((x, 0.8, z)), Vector((0, -1, 0)), 1.6)
        return hit[0].y if hit[0] else -1.0

    def shoulder(x, y):
        hit = whole_tree.ray_cast(Vector((x, y, 1.56)), Vector((0, 0, -1)), 0.4)
        return hit[0].z if hit[0] else 1.40

    def chest(x):
        hit = whole_tree.ray_cast(Vector((x, -0.8, 1.425)), Vector((0, 1, 0)), 1.6)
        return hit[0].y

    # The part that lies on the shoulders. In the middle, behind the neck, it is folded together.
    for row in range(shoulder_rows):
        t = row / shoulder_rows
        for column in range(columns):
            u = column / (columns - 1) * 2 - 1
            x = u * 0.165
            y_back = max(back(x * 0.45, 1.43), -0.02) + 0.012
            y_front = y_back + (chest(x) - 0.012 - y_back) * smooth(0.50, 0.75, abs(u))
            y = y_front + (y_back - y_front) * t
            on_shoulder = min(shoulder(x, y) + 0.022, 1.485)
            z = on_shoulder if abs(u) > 0.5 else min(on_shoulder, 1.45)
            z += (1.425 - z) * (1 - smooth(0, 0.3, t)) * smooth(0.50, 0.75, abs(u))
            side_bone = "LeftShoulder" if x > 0 else "RightShoulder"
            part.add(
                Vector((x, y, z)), (0.12, u * 0.5 + 0.5, CAPE, 0),
                {"Spine2": 1 - 0.4 * abs(u), side_bone: 0.4 * abs(u)},
            )

    # The cloth cannot go inward again below the widest part of the back.
    for row in range(rows):
        t = row / (rows - 1)
        for column in range(columns):
            u = column / (columns - 1) * 2 - 1
            half = 0.165 + 0.10 * smooth(0, 0.9, t)
            x = u * half
            z = top + (bottom - top) * t - 0.03 * (1 - t)
            touch = max(
                back(x * 0.45, height) for height in
                (z, min(z + 0.06, 1.43), min(z + 0.14, 1.43), min(z + 0.24, 1.43), min(z + 0.36, 1.43))
            )
            fold = sin(u * 13 + 0.7 * sin(t * 3)) * (0.005 + 0.022 * t)
            y = max(touch, -0.02) + 0.022 + 0.030 * smooth(0.2, 0.45, t) + 0.085 * t + fold - 0.03 * u * u * (1 - t)
            down = smooth(0.0, 0.5, t)
            part.add(
                Vector((x, y, z)), (t, u * 0.5 + 0.5, CAPE, t * t),
                {"Spine2": (1 - down) + 0.2 * down, "Hips": 0.8 * down},
            )
    for row in range(shoulder_rows + rows - 1):
        for column in range(columns - 1):
            a = row * columns + column
            part.faces.append((a, a + 1, a + columns + 1, a + columns))
    cape = part.finish(body, armature)

    # Round golden pins that hold the cape on the shoulders.
    pins = Part("pins")
    for sign in (-1, 1):
        spot = Vector((sign * 0.135, 0, 0))
        hit = whole_tree.ray_cast(Vector((spot.x, -0.8, 1.425)), Vector((0, 1, 0)), 1.6)
        center = hit[0] + Vector((0, -0.016, 0))
        for ring_radius, out in ((0.030, 0.0), (0.028, 0.008), (0.018, 0.013), (0.0, 0.015)):
            for s in range(16):
                a = 2 * pi * s / 16
                pins.add(
                    center + Vector((cos(a) * ring_radius, -out, sin(a) * ring_radius)),
                    (0.5, 0.5, GOLD, 0), {"Spine2": 0.6, "LeftShoulder" if sign > 0 else "RightShoulder": 0.4},
                )
        first = len(pins.vertices) - 64
        for row in range(3):
            for s in range(16):
                a, b = first + row * 16 + s, first + row * 16 + (s + 1) % 16
                pins.faces.append((a, b, b + 16, a + 16))
    return cape, pins.finish(body, armature)


def dress(body, armature):
    """Call in the rest pose. Returns the new parts."""
    points = [body.matrix_world @ v.co for v in body.data.vertices]
    lowest = min(p.z for p in points)
    rotation = body.matrix_world.to_3x3().normalized()
    normals = [(rotation @ v.normal).normalized() for v in body.data.vertices]
    body.data.calc_loop_triangles()
    triangles = [tuple(t.vertices) for t in body.data.loop_triangles]
    assert abs(lowest) < 0.03, f"the hero should stand on the ground, not at {lowest}"

    # Clothes are fitted around the body without its arms, which hang close to the hips.
    arm_share = body.data.color_attributes["Color"].data
    trunk = [t for t in triangles if max(arm_share[i].color[1] for i in t) < 0.3]
    tree, whole_tree = BVHTree.FromPolygons(points, trunk), BVHTree.FromPolygons(points, triangles)
    surface = points, normals, triangles
    around_waist = [p.y for p in points if abs(p.z - WAIST) < 0.02 and abs(p.x) < 0.2]
    center_y = (min(around_waist) + max(around_waist)) / 2
    return [
        make_hair("beard", {"beard": 330, "mustache": 44}, 1.0, *surface, armature, body),
        make_tunic(*surface, arm_share, body, armature),
        *make_skirt(tree, center_y, body, armature),
        *make_cape(tree, whole_tree, body, armature),
    ]

"""The Minotaur: the body of a very strong man with the head and the neck of a bull, as on Greek vases.

The head comes from our own bull (assets/models/bull.glb, made by convert_bull.py). Its neck is bent, so that it grows
upward out of the shoulders, and a dark mane hides the place where they meet.

Used by convert_heroine.py, runs inside Blender. x = to his left, y = backward, z = up, in map tiles.
Fur is painted like the lion skin of Heracles: red = tone from black over brown and golden to white.
"""
import random
from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
import numpy
from bull_body import EYE_SIZE, SIZE
from hero_outfit import Part, make_skirt, smooth
from heracles_outfit import FUR, show_muscles
from heroine_outfit import EYES, Woman, add_lock, make_body
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BULL = Path(__file__).parent.parent / "assets" / "models" / "bull.glb"
WAIST, HEM = 0.97, 0.60
SMALLER = 0.60  # the head, compared with the bull in the yard
CUT_AT = -2.0 * SIZE  # y of the bull: everything behind it is left out
PIVOT = Vector((0, -4.35, 6.75)) * SIZE  # where the neck of the bull begins to bend
BENDS = 88  # degrees at the shoulders
SITS_AT = Vector((0, 0.000, 1.655))  # this place of the bull's neck comes here on the man
NECK = ((1.36, 0.030, 0.150), (1.50, 0.020, 0.138), (1.66, 0.000, 0.150))  # of the man: height, y of its middle, thickness
rng = random.Random(19)


def _read_bull():
    """Its points, faces, colors, and which points are its eyes."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(BULL))
    new = [item for item in bpy.data.objects if item not in before]
    body = max((item for item in new if item.type == "MESH"), key=lambda item: len(item.data.vertices))
    for item in new:
        if item.type == "ARMATURE":
            item.data.pose_position = "REST"
    bpy.context.view_layer.update()
    _make_smoother(body)
    mesh = body.data
    points = [body.matrix_world @ vertex.co for vertex in mesh.vertices]
    picture = next(node.image for node in body.data.materials[0].node_tree.nodes if node.type == "TEX_IMAGE")
    wide, high = picture.size
    pixels = numpy.array(picture.pixels[:], dtype=numpy.float32).reshape(high, wide, 4)
    colors = [None] * len(points)
    uv = mesh.uv_layers.active.data
    for loop in mesh.loops:
        u, v = uv[loop.index].uv
        colors[loop.vertex_index] = pixels[min(int(v * high), high - 1), min(int(u * wide), wide - 1), :3]
    faces = [tuple(polygon.vertices) for polygon in mesh.polygons]
    for item in new:
        bpy.data.objects.remove(item)
    return points, faces, colors


def _make_smoother(body):
    """In the file the skin is cut into pieces where its picture is cut. Sew them together and make smaller faces."""
    body.modifiers.clear()
    shape = bmesh.new()
    shape.from_mesh(body.data)
    to_world = body.matrix_world
    bmesh.ops.remove_doubles(shape, verts=shape.verts, dist=0.0004)
    far = [v for v in shape.verts if (to_world @ v.co).y > CUT_AT + 0.1 or (to_world @ v.co).z < 3.0 * SIZE]
    bmesh.ops.delete(shape, geom=far, context="VERTS")
    shape.to_mesh(body.data)
    shape.free()
    body.modifiers.new("smoother", "SUBSURF").levels = 1
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier="smoother")


def _pull_to_neck(place, share):
    """The breast of a bull hangs far in front. A man with such a head has a thick but round neck."""
    height = min(max(place.z, NECK[0][0]), NECK[-1][0])
    for (low, y1, r1), (high, y2, r2) in zip(NECK, NECK[1:]):
        if low <= height <= high:
            part = (height - low) / (high - low)
            middle, thick = y1 + (y2 - y1) * part, r1 + (r2 - r1) * part
    away = Vector((place.x, place.y - middle, 0))
    far = away.length
    if far < 0.001:
        return place
    round_ = Vector((0, middle, place.z)) + away * (thick * min(far / thick, 1.0) ** 0.5 / far)
    return place.lerp(round_, share)


def _bend_neck(p):
    """The farther behind the head, the more it is turned down, around the place where the head begins."""
    part = smooth(-0.10, 0.36, p.y - PIVOT.y)
    turned = PIVOT + Matrix.Rotation(-radians(BENDS) * part, 3, "X") @ (p - PIVOT)
    turned.x *= 1 - 0.10 * part
    return turned


def make_bull_head():
    part = Part("bull_head")
    points, faces, colors = _read_bull()
    copies = {}
    for face in faces:
        if any(points[i].y > CUT_AT or points[i].z < 3.6 * SIZE for i in face):
            continue
        for i in face:
            if i in copies:
                continue
            p = _bend_neck(points[i])
            place = SITS_AT + (p - PIVOT) * SMALLER
            place = _pull_to_neck(place, smooth(0.0, 0.26, points[i].y - PIVOT.y))
            low = smooth(1.62, 1.46, place.z)
            red, green, blue = colors[i]
            light = float(0.3 * red + 0.5 * green + 0.2 * blue)
            is_horn = abs(points[i].x) > 1.10 * SIZE and points[i].z > 7.45 * SIZE and points[i].y < -5.3 * SIZE
            tone = 0.80 * light ** 0.75 if is_horn else 0.02 + 0.40 * light
            weights = {"Head": 1 - low}
            neck = low * smooth(1.40, 1.50, place.z)
            weights |= {"Neck": neck, "Spine2": low - neck}
            copies[i] = part.add(place, (tone, 0.62, FUR, 0), {name: w for name, w in weights.items() if w > 0.001})
        part.faces.append(tuple(copies[i] for i in face))
    _add_eyes(part)
    return part


def _add_eyes(part):
    """Dark and wet, with a small light in each."""
    for side in (1, -1):
        look = Vector((side, -0.55, 0.10)).normalized()
        spot = SITS_AT + (Vector((1.05 * side, -6.34, 6.93)) * SIZE - PIVOT) * SMALLER + look * 0.004
        big = EYE_SIZE * SIZE * SMALLER * 1.06
        right = look.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(look)
        for size, tone, out, aside in ((pi / 2, 1.0, 1.0, 0.0), (0.13, 0.85, 1.05, 0.40)):
            aim = (look + up * aside).normalized()
            middle = part.add(spot + aim * big * out, (tone, 1.0, EYES, 0), {"Head": 1})
            rim = [
                part.add(spot + (aim * cos(size) + (right * cos(2 * pi * k / 14) + up * sin(2 * pi * k / 14)) * sin(size)) * big * out,
                         (tone, 0.0, EYES, 0), {"Head": 1})
                for k in range(14)
            ]
            part.faces += [(middle, rim[k], rim[(k + 1) % 14]) for k in range(14)]


def make_mane(person, head):
    """Long dark fur over the shoulders and between them, and shorter on the chest."""
    part, places, areas = Part("mane"), [], []
    for face in person.skin:
        middle = sum((person.points[i] for i in face), Vector()) / len(face)
        if max(person.arm(i) for i in face) > 0.75 or not 1.12 < middle.z < 1.60:
            continue
        behind = smooth(-0.02, 0.05, middle.y - person.middle_y)
        around_neck = smooth(0.27, 0.15, (Vector((middle.x, (middle.y - person.middle_y) * 0.8, 0))).length) * smooth(1.33, 1.44, middle.z)
        spine = behind * smooth(0.15, 0.04, abs(middle.x)) * smooth(1.12, 1.26, middle.z)
        chest = (1 - behind) * smooth(0.13, 0.03, abs(middle.x)) * smooth(1.18, 1.32, middle.z) * 0.8
        thick = max(around_neck, spine, chest)
        if thick < 0.05:
            continue
        a, b, c = (person.points[i] for i in face[:3])
        places.append(face)
        areas.append((b - a).cross(c - a).length * thick)
    for face in rng.choices(places, areas, k=3000):
        shares = [rng.random() for _ in face]
        root = sum((person.points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        normal = person.normals[face[0]]
        high = smooth(1.36, 1.50, root.z)
        way = Vector((root.x * 1.2, 0.30 if root.y > person.middle_y else -0.25, -1)) + Vector([rng.gauss(0, 0.22) for _ in range(3)])
        way = (way - normal * way.dot(normal) * 0.85).normalized()
        long = rng.uniform(0.05, 0.08) + 0.06 * high
        phase = rng.uniform(0, 2 * pi)
        side = normal.cross(way).normalized()
        path = [
            root - normal * 0.004 + normal * (0.006 + 0.022 * high) * sin(pi * min(t * 0.75 + 0.1, 1)) + way * long * t + side * 0.006 * sin(phase + 5 * t) * t
            for t in (0, 0.25, 0.5, 0.75, 1)
        ]
        wide, tone = rng.uniform(0.0032, 0.0062), rng.uniform(0.03, 0.17)
        _add_fur(part, path, root - normal * 0.06, wide, tone, person.bones_near)
    _add_crest(part, head)
    return part


def _add_fur(part, path, away_from, wide, tone, weights):
    """add_lock paints hair; this has the tones of fur."""
    before = len(part.colors)
    add_lock(
        part, path, away_from, lambda t: wide * (1 - 0.85 * smooth(0.45, 1, t)) + 0.0004, rng.random(), lambda t: 0.3 + 0.5 * t, weights,
    )
    for i in range(before, len(part.colors)):
        shade = part.colors[i][0]
        part.colors[i] = (tone * (0.7 + 0.6 * shade), 0.45 + 0.3 * shade, FUR, 0)


def _add_crest(part, head):
    """The same fur goes up along the back of the neck, and ends as curls between the horns."""
    tree = BVHTree.FromPolygons(head.vertices, head.faces)
    points, middle = head.vertices, Vector((0, 0.0, 1.70))
    places, areas = [], []
    for face in head.faces:
        place = sum((points[i] for i in face), Vector()) / len(face)
        if head.colors[face[0]][2] != FUR or place.z < 1.38:
            continue
        behind = smooth(-0.02, 0.06, place.y) * smooth(0.17, 0.07, abs(place.x))
        curls = smooth(0.06, 0.03, abs(place.x)) * smooth(-0.19, -0.13, place.y) * smooth(1.76, 1.80, place.z)
        low = smooth(1.62, 1.50, place.z) * smooth(-0.13, -0.05, place.y)
        thick = max(behind, curls, low)
        if thick > 0.05:
            a, b, c = (points[i] for i in face[:3])
            places.append(face)
            areas.append((b - a).cross(c - a).length * thick)
    for face in rng.choices(places, areas, k=2200):
        shares = [rng.random() for _ in face]
        root = sum((points[i] * s for i, s in zip(face, shares)), Vector()) / sum(shares)
        out = (root - Vector((0, middle.y, min(root.z, middle.z)))).normalized()
        way = Vector((root.x * 2, 0.5 if root.z > 1.72 and root.y > -0.02 else 0, -1 if root.y > -0.02 else -0.35)) + Vector([rng.gauss(0, 0.25) for _ in range(3)])
        if root.z > 1.72 and root.y <= -0.02:
            way.y -= 0.8  # over the forehead
        way = (way - out * way.dot(out) * 0.9).normalized()
        long = rng.uniform(0.04, 0.09) if root.y > -0.02 else rng.uniform(0.025, 0.045)
        path, place = [root - out * 0.003], root
        for t in (0.25, 0.5, 0.75, 1):
            place = place + way * long / 4
            spot, normal, _, _ = tree.find_nearest(place)
            if normal.dot(out) < 0:
                normal = -normal
            away = 0.004 + 0.012 * sin(pi * min(t * 0.8, 1))
            place = place.lerp(spot, 0.5) + normal * away * 0.6
            path.append(place)
        weights = {name: w for name, w in head.weights[face[0]].items()}
        _add_fur(part, path, root - out * 0.06, rng.uniform(0.0032, 0.0060), rng.uniform(0.03, 0.17), lambda p, weights=weights: weights)


def make_tail(person):
    """It hangs behind the cloth and ends with a tuft."""
    part = Part("tail")
    back = max(person.points[i].y for i in person.of("body") if abs(person.points[i].z - 1.0) < 0.03 and abs(person.points[i].x) < 0.05)
    path = [Vector((0, back - 0.02, 1.00)), Vector((0, back + 0.055, 0.97)), Vector((0.005, back + 0.085, 0.85)), Vector((0.012, back + 0.085, 0.68)), Vector((0.02, back + 0.08, 0.50))]
    rows = []
    for k, place in enumerate(path):
        radius = 0.022 - 0.0032 * k
        share = min(k / 4, 1)
        on = {"Hips": 1.0} if k < 2 else {"Hips": 1 - 0.35 * share, "LeftUpLeg": 0.175 * share, "RightUpLeg": 0.175 * share}
        rows.append([part.add(place + Vector((cos(a) * radius, sin(a) * radius, 0)), (0.10, 0.6, FUR, 0), on) for a in (2 * pi * n / 8 for n in range(8))])
    for one, two in zip(rows, rows[1:]):
        part.faces += [(one[n], one[(n + 1) % 8], two[(n + 1) % 8], two[n]) for n in range(8)]
    end = {"Hips": 0.65, "LeftUpLeg": 0.175, "RightUpLeg": 0.175}
    for _ in range(70):
        a, root = rng.uniform(0, 2 * pi), path[-1] + Vector((0, 0, rng.uniform(0, 0.05)))
        out = Vector((cos(a), sin(a), 0))
        lock = [root + out * (0.008 + 0.028 * sin(pi * t * 0.8)) + Vector((0, 0, -0.15 * t)) for t in (0, 0.3, 0.6, 1)]
        before = len(part.colors)
        add_lock(part, lock, root - out, lambda t: 0.008 * (1 - 0.8 * t) + 0.0004, rng.random(), lambda t: 0.5, lambda p: end)
        for i in range(before, len(part.colors)):
            part.colors[i] = (0.05 + 0.05 * part.colors[i][0], 0.6, FUR, 0)
    return part


def tear(skirt):
    """Nobody has given him a new one for many years."""
    from math import atan2
    to_mesh = skirt.matrix_world.inverted()
    for vertex in skirt.data.vertices:
        place = skirt.matrix_world @ vertex.co
        a = atan2(place.y, place.x)
        edge = HEM + 0.045 + 0.035 * sin(a * 5 + 1) + 0.022 * sin(a * 13) + 0.012 * sin(a * 31)
        if place.z < edge:
            place.z = edge
            vertex.co = to_mesh @ place


def dress_minotaur(human, armature):
    """Call in the rest pose. Returns all parts of the model, the body first."""
    person = Woman(human)  # the class is called so, but it knows any body from MPFB
    show_muscles(person, amount=0.75)
    joints = {bone.name.split(":")[1]: armature.matrix_world @ bone.head_local for bone in armature.data.bones}
    around = [person.points[i].y for i in person.of("body") if abs(person.points[i].z - WAIST) < 0.02 and person.arm(i) < 0.1]
    person.middle_y = (min(around) + max(around)) / 2

    body = make_body(person, joints, HEM, WAIST, lambda p: -1)
    mans_head = {i for i, p in enumerate(body.vertices) if p.z > 1.475 and body.colors[i][1] < 0.2 and abs(p.x) < 0.14}
    body.faces = [face for face in body.faces if not all(i in mans_head for i in face)]
    head = make_bull_head()
    parts = [part.finish(human, armature) for part in (body, head, make_mane(person, head), make_tail(person))]
    skirt, belt = make_skirt(person.trunk_tree, person.middle_y, human, armature, WAIST, HEM, loose=0.9)
    tear(skirt)
    return [*parts, skirt, belt]

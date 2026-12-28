"""Turns the usual boar into the old leader of the herd: high shoulders, a mane, scars, long tusks and a bronze collar.

Used by convert_boar.py inside Blender, after boar_body.py. The boar faces -Y, X is to its left and Z is up.
"""
import random
from math import cos, exp, pi, sin

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import convex_hull_2d
from mathutils.kdtree import KDTree

from boar_body import BONES, PICTURE, choose

EAR_LEFT_WHOLE = 0.5  # the rest of the left ear was torn off long ago
BRISTLES = 1100
CHAIN_LENGTH = 0.17
THROAT = 0.42  # everything lower is legs
COLLAR_AT = 0.42  # part of the neck, from the chest to the head
PLATE = (0.066, 0.100)  # half of its width along the neck, and of its height around it
# The spear on the plates: (how high, half of its width), from the end of the shaft to the tip.
SPEAR = ((-0.082, 0.006), (0.012, 0.006), (0.014, 0.011), (0.023, 0.023), (0.038, 0.026), (0.062, 0.014), (0.086, 0.0005))

# Old wounds as (side, points): side is 1 for the left and -1 for the right, every point is (y, z) seen from there.
SCARS = (
    (1, ((0.02, 0.86), (0.10, 0.70), (0.13, 0.52))), (1, ((0.09, 0.87), (0.17, 0.71), (0.20, 0.55))),
    (1, ((0.16, 0.86), (0.24, 0.72), (0.27, 0.58))), (1, ((-0.36, 0.72), (-0.27, 0.62), (-0.24, 0.50))),
    (1, ((-0.72, 0.62), (-0.63, 0.56), (-0.55, 0.47))),
    (-1, ((-0.30, 0.90), (-0.20, 0.74), (-0.18, 0.54))), (-1, ((-0.21, 0.90), (-0.11, 0.76), (-0.09, 0.60))),
    (-1, ((0.30, 0.76), (0.40, 0.68), (0.52, 0.66))), (-1, ((-0.66, 0.60), (-0.58, 0.50))),
)
SCAR_WIDTH = 0.0085
SCAR_COLOR, SCAR_EDGE = (0.66, 0.50, 0.43), (0.13, 0.08, 0.06)


def _soft(part):
    part = np.clip(part, 0.0, 1.0)
    return part * part * (3 - 2 * part)


def grow(body) -> None:
    """Higher and wider shoulders, a thicker neck, half of the left ear."""
    _, ear, tip = BONES["left_ear"]
    way = tip - ear
    for vertex in body.data.vertices:
        x, y, z = vertex.co
        part = (vertex.co - ear).dot(way) / way.length_squared
        if part > EAR_LEFT_WHOLE and (vertex.co - ear - way * part).length < 0.09 and x > 0.10:
            uneven = 0.10 * sin(y * 160)
            vertex.co -= way * (part - EAR_LEFT_WHOLE) * (0.88 + uneven)
            continue
        front = exp(-((y + 0.20) / 0.27) ** 2)
        vertex.co.z += 0.115 * front * float(_soft((z - 0.45) / 0.35))
        vertex.co.x *= 1 + 0.17 * front * float(_soft((z - 0.30) / 0.20))


def _bake_places(body) -> np.ndarray:
    """For every pixel of the fur picture: where on the body it is."""
    places = bpy.data.images.new("places", PICTURE, PICTURE, float_buffer=True, is_data=True)
    nodes = body.data.materials[0].node_tree.nodes
    node = nodes.new("ShaderNodeTexImage")
    node.image = places
    nodes.active = node
    choose(body)
    bpy.context.scene.cycles.samples = 1  # Blender adds places of all the samples together
    bpy.ops.object.bake(type="POSITION", use_selected_to_active=False, margin=6)
    nodes.remove(node)
    pixels = np.array(places.pixels[:], dtype=np.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(places)
    return pixels


def _on_skin(body, side: int, y: float, z: float) -> Vector:
    is_hit, place, _, _ = body.ray_cast(Vector((side, y, z)), Vector((-side, 0, 0)))
    if not is_hit:
        raise ValueError(f"No skin for a scar at {side, y, z}")
    return place


def _scar_line(body, side: int, points) -> list[Vector]:
    """Many places close to each other, so the line follows the round body."""
    line = []
    for (y1, z1), (y2, z2) in zip(points, points[1:]):
        for i in range(12):
            part = i / 12
            line.append(_on_skin(body, side, y1 + (y2 - y1) * part + 0.004 * sin(i * 1.7), z1 + (z2 - z1) * part))
    return [*line, _on_skin(body, side, *points[-1])]


def paint(body) -> None:
    """Darker fur with grey hair on the face and the mane, and scars."""
    picture = next(n for n in body.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE").image
    places = _bake_places(body)
    pixels = np.array(picture.pixels[:], dtype=np.float32).reshape(-1, 4)
    fur = pixels[:, :3]
    light = fur.mean(axis=1, keepdims=True)
    fur = (light + (fur - light) * 0.4) * np.array((0.60, 0.55, 0.52))
    y, z = places[:, 1:2], places[:, 2:3]
    old = np.maximum(_soft((-0.56 - y) / 0.20) * 0.55, _soft((z - 0.86) / 0.12) * 0.35)
    fur = fur * (1 - old) + (light * 1.15 * np.array((0.86, 0.83, 0.79))) * old

    for side, points in SCARS:
        line = _scar_line(body, side, points)
        far = np.full((len(places), 1), 9.0, dtype=np.float32)
        for i, (a, b) in enumerate(zip(line, line[1:])):
            a, way = np.array(a), np.array(b - a)
            part = np.clip(((places - a) @ way) / (way @ way), 0, 1)[:, None]
            # The ends of a scar are thin, so everything is farther from them.
            thin = 1 - abs(2 * (i + 0.5) / len(line) - 1) ** 3 * 0.75
            far = np.minimum(far, np.linalg.norm(places - a - part * way, axis=1, keepdims=True) / thin)
        edge = 1 - _soft((far - SCAR_WIDTH) / (SCAR_WIDTH * 1.3))
        middle = 1 - _soft((far - SCAR_WIDTH * 0.45) / (SCAR_WIDTH * 0.6))
        fur = fur * (1 - 0.75 * edge) + np.array(SCAR_EDGE) * 0.75 * edge
        fur = fur * (1 - middle) + np.array(SCAR_COLOR) * (0.75 + 0.5 * light) * middle
    pixels[:, :3] = np.clip(fur, 0, 1)
    picture.pixels = pixels.ravel()
    picture.pack()


def add_mane(body) -> None:
    """Stiff bristles from between the ears to the middle of the back. Each one has the color of the fur under it."""
    rng = random.Random(8)
    fur = body.data.uv_layers.active.data
    corner_of = {loop.vertex_index: loop.index for loop in body.data.loops}
    points, faces, colors = [], [], []
    while len(points) < BRISTLES * 4:
        along = rng.random()
        y = -0.50 + 0.86 * along
        x = rng.gauss(0, 0.032 + 0.02 * sin(pi * along))
        is_hit, place, normal, face = body.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))
        if not is_hit or normal.z < 0.45:
            continue
        length = (0.055 + 0.10 * sin(pi * min(along * 1.5, 1)) ** 0.7 * (1 - 0.5 * along)) * rng.uniform(0.6, 1.15)
        way = (normal + Vector((rng.gauss(0, 0.16), 0.75 + rng.gauss(0, 0.2), 0.25))).normalized()
        across = way.cross(Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))).normalized()
        thick = rng.uniform(0.0045, 0.0075)
        first = len(points)
        root = place - normal * 0.008
        for k in range(3):
            angle = 2 * pi * k / 3
            points.append(root + (across * cos(angle) + way.cross(across) * sin(angle)) * thick)
        points.append(root + way * length + Vector((0, 0.18 * length, -0.10 * length)))
        faces += [(first + k, first + (k + 1) % 3, first + 3) for k in range(3)]
        corner = corner_of[body.data.polygons[face].vertices[0]]
        colors.append(tuple(fur[corner].uv))
    mesh = bpy.data.meshes.new("mane")
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(body.data.materials[0])
    layer = mesh.uv_layers.new(name=body.data.uv_layers.active.name)
    for loop in mesh.loops:
        layer.data[loop.index].uv = colors[loop.vertex_index // 4]
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    mane = bpy.data.objects.new("mane", mesh)
    bpy.context.collection.objects.link(mane)
    choose(body)
    mane.select_set(True)
    bpy.ops.object.join()


def _add_ring(points: list, faces: list, middles: list[Vector], outs: list[Vector], section) -> None:
    """A closed ring. section: its cut as (outward, aside) pairs."""
    first, count, sides = len(points), len(middles), len(section)
    for i, (middle, out) in enumerate(zip(middles, outs)):
        forward = (middles[(i + 1) % count] - middles[i - 1]).normalized()
        aside = forward.cross(out).normalized()
        points += [middle + out * a + aside * b for a, b in section]
    for i in range(count):
        for k in range(sides):
            a, b = first + i * sides, first + (i + 1) % count * sides
            faces.append((a + k, a + (k + 1) % sides, b + (k + 1) % sides, b + k))


def add_collar(body):
    """A bronze band around the neck, with what is left of a chain. Returns it, the plates on it and their signs."""
    _, start, end = BONES["neck"]
    middle, way = start.lerp(end, COLLAR_AT), (end - start).normalized()
    up = Vector((1, 0, 0)).cross(way).normalized()
    if up.z < 0:
        up.negate()
    count = 48
    near = [vertex.co - middle for vertex in body.data.vertices
            if abs((vertex.co - middle).dot(way)) < 0.035 and vertex.co.z > THROAT]
    cut = [Vector((off.x, off.dot(up))) for off in near]
    corners = [cut[i] for i in convex_hull_2d(cut)]  # metal does not follow the hollows of the neck
    reach, outs = [], []
    for i in range(count):
        angle = 2 * pi * i / count
        ray = Vector((cos(angle), sin(angle)))
        # Every side of the cut stops the ray at some distance; the ray leaves the neck where the nearest one is.
        stops = []
        for a, b in zip(corners, corners[1:] + corners[:1]):
            side = b - a
            down = ray.cross(side)
            if abs(down) > 1e-9 and a.cross(side) / down > 0 and -0.001 <= a.cross(ray) / down <= 1.001:
                stops.append(a.cross(side) / down)
        reach.append(min(stops))
        outs.append(Vector((ray.x, 0, 0)) + up * ray.y)
    for _ in range(2):
        reach = [(reach[i - 1] + 2 * r + reach[(i + 1) % count]) / 4 for i, r in enumerate(reach)]
    points, faces = [], []
    band = [(0.004, -0.030), (0.016, -0.028), (0.016, -0.020), (0.011, -0.016), (0.011, 0.016), (0.016, 0.020),
            (0.016, 0.028), (0.004, 0.030)]
    _add_ring(points, faces, [middle + out * r for out, r in zip(outs, reach)], outs, band)
    # The chain hangs from the throat. Every link is turned across the one before it.
    place = middle - up * (reach[count * 3 // 4] + 0.016)
    for link in range(4):
        place = place + Vector((0, 0.004 * link, -0.040))
        side = Vector((1, 0, 0)) if link % 2 else Vector((0, 1, 0))
        around = [side * (0.017 * cos(2 * pi * i / 14)) + Vector((0, 0, 0.028 * sin(2 * pi * i / 14))) for i in range(14)]
        wire = [(0.0065 * cos(pi * k / 3), 0.0065 * sin(pi * k / 3)) for k in range(6)]
        _add_ring(points, faces, [place + a for a in around], [a.normalized() for a in around], wire)

    def on_band(side: int, across: float, high: float, thick: float) -> Vector:
        """A place on the side of the neck, on a flat plate that touches the band."""
        i = 0 if side > 0 else count // 2
        out, around = outs[i], (outs[(i + 1) % count] - outs[i - 1]).normalized() * side
        return middle + out * (reach[i] + thick) + way * across + around * high

    return _metal("collar", points, faces), *_make_plates(on_band)


def _make_plates(on_band) -> tuple:
    """An oval plate on each side of the neck, with a spear beaten into it."""
    points, faces = [], []
    rings = ((0.6, 0.0), (1.0, 0.004), (1.0, 0.026), (0.90, 0.028), (0.84, 0.022), (0.4, 0.023))  # size, thickness
    for side in (1, -1):
        first = len(points)
        for size, thick in rings:
            points += [on_band(side, PLATE[0] * size * cos(2 * pi * k / 32), PLATE[1] * size * sin(2 * pi * k / 32), thick)
                       for k in range(32)]
        for ring in range(len(rings) - 1):
            a, b = first + ring * 32, first + (ring + 1) * 32
            faces += [(a + k, a + (k + 1) % 32, b + (k + 1) % 32, b + k) for k in range(32)]
        faces.append(tuple(first + (len(rings) - 1) * 32 + k for k in range(32)))
    plates = _metal("collar_plates", points, faces)

    points, faces = [], []
    for side in (1, -1):
        first = len(points)
        for high, half in SPEAR:
            ridge = 0.026 + min(half, 0.012) * 0.6
            points += [on_band(side, -half, high, 0.020), on_band(side, 0, high, ridge), on_band(side, half, high, 0.020)]
        for i in range(first, len(points) - 3, 3):
            faces += [(i, i + 1, i + 4, i + 3), (i + 1, i + 2, i + 5, i + 4), (i + 2, i, i + 3, i + 5)]
        faces += [(first, first + 1, first + 2), (len(points) - 1, len(points) - 2, len(points) - 3)]
    return plates, _metal("sign", points, faces)


def _metal(name: str, points: list, faces: list):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.27, 0.10, 1)
    mesh.materials.append(material)
    collar = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(collar)
    choose(collar)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return collar


def hang_on_skin(collar, body, *stiff) -> None:
    """The collar moves with the skin under it, so the neck never comes out through the metal.

    stiff: things on the two sides of it that never bend.
    """
    skin = KDTree(len(body.data.vertices))
    for vertex in body.data.vertices:
        skin.insert(vertex.co, vertex.index)
    skin.balance()
    names = [group.name for group in body.vertex_groups]

    def follow(item, vertices: list[int], place: Vector) -> None:
        """These points move like the skin near this place."""
        shares: dict[str, float] = {}
        for _, i, _ in skin.find_n(place, 12):
            for share in body.data.vertices[i].groups:
                shares[names[share.group]] = shares.get(names[share.group], 0) + share.weight
        best = sorted(shares.items(), key=lambda pair: -pair[1])[:4]
        for name, share in best:
            group = item.vertex_groups.get(name) or item.vertex_groups.new(name=name)
            group.add(vertices, share / sum(value for _, value in best), "REPLACE")

    lowest = min((v for v in collar.data.vertices), key=lambda v: v.co.z).co
    for vertex in collar.data.vertices:
        # The whole chain hangs from one place.
        is_chain = abs(vertex.co.x) < 0.03 and vertex.co.z < lowest.z + CHAIN_LENGTH
        follow(collar, [vertex.index], lowest + Vector((0, 0, CHAIN_LENGTH)) if is_chain else vertex.co)
    plates = stiff[0].data.vertices
    for side in (1, -1):
        middle = sum((v.co for v in plates if v.co.x * side > 0), Vector()) / (len(plates) / 2)
        for item in stiff:
            follow(item, [v.index for v in item.data.vertices if v.co.x * side > 0], middle)

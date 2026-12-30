"""Makes the bull ready for the game: a body that stands straight, new horns, eyes, a hanging tail and bones.

Used by convert_bull.py inside Blender. The bull faces -Y, X is to its left and Z is up. Sizes are in map tiles.
"""
from math import cos, pi, sin

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from animal_bones import choose
from scars import soft

SIZE = 0.21  # the back is 1.6 tiles high
LOWER = 0.22  # the downloaded body hangs this much too high over its standing legs
# In the downloaded model the legs hang in the air. In its walk every leg stands straight for a moment.
WALK_FPS = 24
STANDS_AT = {"front_l": 10, "front_r": 36, "back_l": 46, "back_r": 24}  # frame of the walk
# How far a front leg is moved to stand under the shoulder: (height, forward or back).
STRAIGHTER = {
    "front_l": ((0.7, -0.30), (1.5, -0.19), (2.0, -0.10), (2.3, 0.0)),
    "front_r": ((0.7, 0.25), (1.0, 0.18), (1.5, 0.06), (2.0, -0.13), (2.3, 0.0)),
}
TAIL_ROOT, TAIL_LENGTH, TAIL_BEND = (4.72, 6.72), 0.74, 0.34

HORN = ((0.90, -5.62, 7.66), (1.45, -5.70, 7.72), (2.00, -6.02, 7.86), (2.38, -6.52, 8.22), (2.44, -6.88, 8.78), (2.28, -6.98, 9.36))
HORN_THICK = (0.27, 0.25, 0.215, 0.165, 0.10, 0.012)
EYE = Vector((1.05, -6.34, 6.93))
EYE_SIZE = 0.20
SKIN, TAIL, HARD = 0, 1, 2  # kinds of points


def spot(x: float, y: float, z: float) -> Vector:
    """A place that was measured on the downloaded model."""
    return Vector((x, y, z)) * SIZE


# name: (parent, where it starts, where it ends)
BONES = {
    "hips": (None, spot(0, 3.30, 6.00), spot(0, 1.80, 5.95)),
    "spine": ("hips", spot(0, 1.80, 5.95), spot(0, -0.20, 5.80)),
    "chest": ("spine", spot(0, -0.20, 5.80), spot(0, -2.80, 6.00)),
    "neck": ("chest", spot(0, -2.80, 6.00), spot(0, -3.90, 6.50)),
    "neck_end": ("neck", spot(0, -3.90, 6.50), spot(0, -4.95, 7.00)),
    "head": ("neck_end", spot(0, -4.95, 7.00), spot(0, -7.00, 5.45)),
    "tail": ("hips", spot(0, 4.75, 6.66), spot(0, 5.05, 5.40)),
    "tail_middle": ("tail", spot(0, 5.05, 5.40), spot(0, 5.02, 3.70)),
    "tail_end": ("tail_middle", spot(0, 5.02, 3.70), spot(0, 4.98, 1.60)),
}
for _side, _x in (("left", 1), ("right", -1)):
    BONES |= {
        f"{_side}_ear": ("head", spot(1.10 * _x, -5.85, 7.20), spot(2.20 * _x, -5.40, 7.05)),
        f"{_side}_blade": ("chest", spot(0.60 * _x, -1.90, 6.20), spot(0.98 * _x, -3.30, 4.30)),
        f"{_side}_arm": (f"{_side}_blade", spot(0.98 * _x, -3.30, 4.30), spot(0.98 * _x, -2.12, 3.30)),
        f"{_side}_forearm": (f"{_side}_arm", spot(0.98 * _x, -2.12, 3.30), spot(0.95 * _x, -2.08, 1.95)),
        f"{_side}_front_shin": (f"{_side}_forearm", spot(0.95 * _x, -2.08, 1.95), spot(0.95 * _x, -2.05, 0.72)),
        f"{_side}_front_hoof": (f"{_side}_front_shin", spot(0.95 * _x, -2.05, 0.72), spot(0.95 * _x, -2.42, 0.02)),
        f"{_side}_thigh": ("hips", spot(1.00 * _x, 3.45, 5.10), spot(1.14 * _x, 2.40, 3.70)),
        f"{_side}_calf": (f"{_side}_thigh", spot(1.14 * _x, 2.40, 3.70), spot(1.12 * _x, 4.12, 2.30)),
        f"{_side}_back_shin": (f"{_side}_calf", spot(1.12 * _x, 4.12, 2.30), spot(1.09 * _x, 4.40, 0.75)),
        f"{_side}_back_hoof": (f"{_side}_back_shin", spot(1.09 * _x, 4.40, 0.75), spot(1.09 * _x, 4.02, 0.02)),
    }

# How thick the body is around a bone, in tiles.
THICK = {name: thick * SIZE for name, thick in {
    "hips": 1.60, "spine": 1.85, "chest": 1.95, "neck": 1.65, "neck_end": 1.35, "head": 1.05,
    "tail": 0.17, "tail_middle": 0.14, "tail_end": 0.18, "ear": 0.30, "blade": 0.85, "arm": 0.75, "forearm": 0.40,
    "front_shin": 0.27, "front_hoof": 0.34, "thigh": 1.00, "calf": 0.60, "back_shin": 0.33, "back_hoof": 0.38,
}.items()}


def _mark(body, kinds: np.ndarray) -> None:
    """Remember for every point what it is: SKIN, TAIL or HARD."""
    body.data.attributes.new("kind", "INT", "POINT").data.foreach_set("value", kinds.astype(np.int32))


def hold_together(body) -> None:
    """The tail hangs close to the legs but must not follow them, and horns and eyes must not bend."""
    kinds = np.zeros(len(body.data.vertices), dtype=np.int32)
    body.data.attributes["kind"].data.foreach_get("value", kinds)
    names = {group.index: group.name for group in body.vertex_groups}
    for vertex in body.data.vertices:
        if kinds[vertex.index] == SKIN:
            continue
        kept = {"head": 1.0}
        if kinds[vertex.index] == TAIL:
            high = float(soft((vertex.co.z / SIZE - 5.9) / 0.8))  # the root moves with the body
            joints = [BONES[name][1].z for name in ("tail_middle", "tail_end")]
            lower = [float(soft((joint - vertex.co.z) / (0.8 * SIZE) + 0.5)) for joint in joints]
            kept = {"hips": high, "tail": (1 - high) * (1 - lower[0]), "tail_middle": (1 - high) * lower[0] * (1 - lower[1]),
                    "tail_end": (1 - high) * lower[0] * lower[1]}
        for index in [group.group for group in vertex.groups]:
            if names[index] not in kept:
                body.vertex_groups[index].remove([vertex.index])
        for name, share in kept.items():
            if share > 0.01:
                body.vertex_groups[name].add([vertex.index], share, "REPLACE")
            else:
                body.vertex_groups[name].remove([vertex.index])
    body.data.attributes.remove(body.data.attributes["kind"])


def _shares(body, words) -> dict[str, np.ndarray]:
    """How much every point follows the bones whose names have that word."""
    names = {group.index: group.name for group in body.vertex_groups}
    shares = {word: np.zeros(len(body.data.vertices)) for word in words}
    for vertex in body.data.vertices:
        for group in vertex.groups:
            for word in words:
                if word in names[group.group]:
                    shares[word][vertex.index] += group.weight
    return shares


def _walking(body, frame: int) -> np.ndarray:
    """Where the points are in one frame of the downloaded walk, turned the same way as the body that does not walk."""
    bpy.context.scene.frame_set(frame)
    bent = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    places = np.array([bent.matrix_world @ vertex.co for vertex in bent.data.vertices])
    return places * (-100, -100, 100)  # that body is in centimeters


def _stand(body) -> np.ndarray:
    """The trunk of the model as it was made, on four legs that stand on the ground."""
    whole = np.array([vertex.co for vertex in body.data.vertices])
    trunk = whole - (0, 0, LOWER)
    places = trunk.copy()
    for leg, share in _shares(body, STANDS_AT).items():
        stepping = _walking(body, STANDS_AT[leg])
        top = (share > 0.3) & (share < 0.7)  # where the leg grows out of the trunk both have to agree
        away = (trunk[top] - stepping[top]).mean(axis=0)
        stepping += away * (1, 1, 0)
        if leg in STRAIGHTER:
            heights, moves = zip(*STRAIGHTER[leg])
            stepping[:, 1] += np.interp(stepping[:, 2], heights, moves)
        # The toes were too long for a bull.
        ankle = float(np.median(stepping[(share > 0.9) & (abs(stepping[:, 2] - 0.8) < 0.15)][:, 1]))
        toe = stepping[:, 1] < ankle - 0.25
        low = 1 - soft((stepping[:, 2] - 0.45) / 0.4)
        stepping[:, 1] += np.where(toe, (ankle - 0.25 - stepping[:, 1]) * 0.35 * low, 0)
        places += share.clip(0, 1)[:, None] * (stepping - trunk)
    return places


def _hang_tail(places: np.ndarray, share: np.ndarray) -> None:
    """The tail stuck out straight behind. Now it bends at its root and hangs. share: how much a point belongs to it."""
    y, z = TAIL_ROOT
    for i in np.nonzero((share > 0.02) & (places[:, 1] > y))[0]:
        before = places[i].copy()
        along = (places[i, 1] - y) * TAIL_LENGTH
        off = places[i, 2] - z
        angle = min(along / TAIL_BEND, pi / 2)
        down = max(along - TAIL_BEND * pi / 2, 0)
        tuft = 1 + 0.7 * float(soft((down - 3.4) / 0.5))  # a bull has a thick one
        off *= tuft
        places[i, 0] *= tuft
        places[i, 1] = y + (TAIL_BEND + off) * sin(angle) - 0.02 * down
        places[i, 2] = z - TAIL_BEND + (TAIL_BEND + off) * cos(angle) - down
        places[i] = before + (places[i] - before) * float(soft(share[i] * 2))


def _make_stronger(places: np.ndarray) -> None:
    """A bull has a high thick neck, which a cow does not have."""
    x, y, z = places.T
    crest = np.exp(-((y + 3.1) / 1.35) ** 2)
    x *= 1 + 0.15 * crest * soft((z - 3.6) / 1.2)
    z += 0.55 * crest * soft((z - 5.8) / 1.6)


def _shape_head(places: np.ndarray) -> None:
    """A wider nose, and ears that can be seen from far away."""
    x, y, z = places.T
    x *= 1 + 0.42 * soft((-6.25 - y) / 0.6) * (abs(x) < 1.2)
    side = np.sign(x)
    out = np.clip(abs(x) - 1.12, 0, None)
    ear = (out > 0) & (y > -6.3) & (y < -5.5) & (z > 6.8) & (z < 7.49)
    middle = 7.20
    bigger = 1 + 0.75 * soft(out / 0.35)
    x[ear] += (side * out * 0.40)[ear]
    z[ear] = (middle + (z - middle) * bigger - 0.22 * out)[ear]
    y[ear] += (0.45 * out)[ear]


def _small_pieces(mesh) -> list:
    """Points that are not joined with the body any more."""
    seen, pieces = set(), []
    for first in mesh.verts:
        if first in seen:
            continue
        seen.add(first)
        piece = [first]
        for vertex in piece:  # it grows while we go through it
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other not in seen:
                    seen.add(other)
                    piece.append(other)
        pieces.append(piece)
    biggest = max(pieces, key=len)
    return [vertex for piece in pieces if piece is not biggest for vertex in piece]


def _cut_horns(body) -> None:
    mesh = bmesh.new()
    mesh.from_mesh(body.data)
    bmesh.ops.remove_doubles(mesh, verts=mesh.verts, dist=0.0005)
    horns = [v for v in mesh.verts if abs(v.co.x) > 1.12 and v.co.z > 7.50 and v.co.y < -5.35]
    bmesh.ops.delete(mesh, geom=horns, context="VERTS")
    bmesh.ops.delete(mesh, geom=_small_pieces(mesh), context="VERTS")
    bmesh.ops.holes_fill(mesh, edges=[edge for edge in mesh.edges if edge.is_boundary], sides=0)
    bmesh.ops.triangulate(mesh, faces=[face for face in mesh.faces if len(face.verts) > 4])
    bmesh.ops.recalc_face_normals(mesh, faces=mesh.faces)
    # The head was made of flat sides with sharp corners.
    head = [v for v in mesh.verts if v.co.y < -4.9 and abs(v.co.x) < 1.35]
    for _ in range(5):
        bmesh.ops.smooth_vert(mesh, verts=head, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    mesh.to_mesh(body.data)
    mesh.free()


def curve(points, part: float) -> Vector:
    """A soft line through the points. part: from 0 to 1."""
    at = min(max(part, 0.0), 1.0) * (len(points) - 1)
    i = min(int(at), len(points) - 2)
    t = at - i
    a, b, c, d = (Vector(points[min(max(k, 0), len(points) - 1)]) for k in range(i - 1, i + 3))
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3)


def _new_part(name: str, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    part = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(part)
    return part


def _horn(side: int):
    around, along = 14, 28
    points, faces = [], []
    for i in range(along + 1):
        part = i / along
        middle = curve(HORN, part)
        way = (curve(HORN, part + 0.01) - curve(HORN, part - 0.01)).normalized()
        across = way.cross(Vector((0, 0, 1))).normalized()
        up = across.cross(way)
        thick = float(np.interp(part * (len(HORN) - 1), range(len(HORN)), HORN_THICK))
        thick *= 1 + 0.025 * sin(part * 75) * max(0, 1 - part * 2.2)  # rings near the head
        for k in range(around):
            angle = 2 * pi * k / around
            point = middle + (across * cos(angle) + up * sin(angle) * 0.92) * thick
            points.append((point.x * side, point.y, point.z))
    for i in range(along):
        for k in range(around):
            a, b = i * around + k, i * around + (k + 1) % around
            face = (a, b, b + around, a + around)
            faces.append(face[::-1] if side > 0 else face)
    return _new_part("horn", points, faces)


def _eye(body, side: int) -> list:
    """A ball with a thick lid around it, turned a little forward."""
    look = Vector((side, -0.30, 0.08)).normalized()
    is_hit, place, _, _ = body.ray_cast(Vector((EYE.x * side, EYE.y, EYE.z)) + look * 2, -look)
    if not is_hit:
        raise ValueError("No skin where the eye has to be")
    turned = look.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=EYE_SIZE)
    ball = bpy.context.object
    middle = place - look * EYE_SIZE * 0.55
    ball.data.transform(Matrix.Translation(middle) @ turned)
    body[f"eye_{'left' if side > 0 else 'right'}"], body["look"] = middle * SIZE, (abs(look.x), look.y, look.z)  # for bull_paint.py
    bpy.ops.mesh.primitive_torus_add(major_segments=20, minor_segments=8, major_radius=EYE_SIZE * 1.02, minor_radius=EYE_SIZE * 0.32)
    lid = bpy.context.object
    lid.data.transform(Matrix.Translation(place - look * EYE_SIZE * 0.10) @ turned @ Matrix.Diagonal((1.22, 0.80, 1, 1)))
    return [ball, lid]


def load(source: str):
    """One body that stands, with new horns and eyes. It has no bones yet."""
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    scene = bpy.context.scene
    fps, scene.render.fps = scene.render.fps, WALK_FPS
    bpy.ops.import_scene.gltf(filepath=source)
    scene.render.fps = fps
    body = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    places = _stand(body)
    tail = _shares(body, ("tail",))["tail"]
    _hang_tail(places, tail)
    _make_stronger(places)
    _shape_head(places)
    body.parent = None
    body.modifiers.clear()
    body.vertex_groups.clear()
    body.matrix_world.identity()
    for item in list(bpy.data.objects):
        if item != body:
            bpy.data.objects.remove(item)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    for vertex, place in zip(body.data.vertices, places):
        vertex.co = place
    _mark(body, np.where(tail > 0.5, TAIL, SKIN))
    if body.data.has_custom_normals:
        choose(body)
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    _cut_horns(body)
    parts = [part for side in (1, -1) for part in (_horn(side), *_eye(body, side))]
    choose(body)
    for part in parts:
        _mark(part, np.full(len(part.data.vertices), HARD))
        part.select_set(True)
    bpy.ops.object.join()
    body.name = body.data.name = "bull"
    body.data.transform(Matrix.Scale(SIZE, 4))
    bpy.ops.object.shade_smooth()
    return body

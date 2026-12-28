"""Makes the boar light enough for the game: fewer triangles, one small picture for the fur, tusks and bones.

Used by convert_boar.py inside Blender. The boar faces -Y, X is to its left and Z is up. Sizes are in map tiles.
"""
from math import cos, pi, sin

import bpy
from mathutils import Vector

SIZE = 0.9  # the downloaded boar is 1.9 tiles long
FEET = -0.546  # where the ground is in the downloaded model
TRIANGLES = 16_000
PICTURE = 1024  # pixels
TUSK_COLOR = (0.62, 0.52, 0.34, 1)


def spot(x: float, y: float, z: float) -> Vector:
    """A place that was measured on the downloaded model."""
    return Vector((x, y, z - FEET)) * SIZE


# name: (parent, where it starts, where it ends)
BONES = {
    "hips": (None, spot(0, 0.70, 0.25), spot(0, 0.42, 0.25)),
    "spine": ("hips", spot(0, 0.42, 0.25), spot(0, 0.10, 0.22)),
    "chest": ("spine", spot(0, 0.10, 0.22), spot(0, -0.25, 0.20)),
    "neck": ("chest", spot(0, -0.25, 0.20), spot(0, -0.50, 0.20)),
    "head": ("neck", spot(0, -0.50, 0.20), spot(0, -0.93, 0.08)),
    "tail": ("hips", spot(0, 0.84, 0.29), spot(0, 0.91, 0.18)),
    "tail_end": ("tail", spot(0, 0.91, 0.18), spot(0, 0.94, 0.02)),
}
for _side, _x in (("left", 1), ("right", -1)):
    BONES |= {
        f"{_side}_ear": ("head", spot(0.15 * _x, -0.55, 0.36), spot(0.26 * _x, -0.60, 0.48)),
        f"{_side}_blade": ("chest", spot(0.10 * _x, -0.24, 0.36), spot(0.14 * _x, -0.35, 0.08)),
        f"{_side}_arm": (f"{_side}_blade", spot(0.14 * _x, -0.35, 0.08), spot(0.14 * _x, -0.21, -0.09)),
        f"{_side}_forearm": (f"{_side}_arm", spot(0.14 * _x, -0.21, -0.09), spot(0.14 * _x, -0.235, -0.29)),
        f"{_side}_front_shin": (f"{_side}_forearm", spot(0.14 * _x, -0.235, -0.29), spot(0.14 * _x, -0.24, -0.44)),
        f"{_side}_front_hoof": (f"{_side}_front_shin", spot(0.14 * _x, -0.24, -0.44), spot(0.14 * _x, -0.30, -0.54)),
        f"{_side}_thigh": ("hips", spot(0.13 * _x, 0.69, 0.14), spot(0.14 * _x, 0.56, -0.10)),
        f"{_side}_calf": (f"{_side}_thigh", spot(0.14 * _x, 0.56, -0.10), spot(0.14 * _x, 0.80, -0.23)),
        f"{_side}_back_shin": (f"{_side}_calf", spot(0.14 * _x, 0.80, -0.23), spot(0.14 * _x, 0.735, -0.44)),
        f"{_side}_back_hoof": (f"{_side}_back_shin", spot(0.14 * _x, 0.735, -0.44), spot(0.14 * _x, 0.67, -0.54)),
    }


def choose(item) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    item.select_set(True)
    bpy.context.view_layer.objects.active = item


def load(source: str):
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    bpy.ops.import_scene.gltf(filepath=source)
    fine = next(o for o in bpy.data.objects if o.type == "MESH")
    place = fine.matrix_world.copy()
    fine.parent = None
    fine.data.transform(place)
    fine.matrix_world.identity()
    for vertex in fine.data.vertices:
        vertex.co = spot(*vertex.co)
    return fine


def simplify(fine):
    """A copy with fewer triangles, whose picture is drawn again from the detailed one."""
    body = fine.copy()
    body.data = fine.data.copy()
    body.name = "boar"
    bpy.context.collection.objects.link(body)
    choose(body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0002)
    bpy.ops.object.mode_set(mode="OBJECT")
    fewer = body.modifiers.new("Fewer", "DECIMATE")
    fewer.ratio = TRIANGLES / len(body.data.polygons)
    fewer.use_symmetry = True
    bpy.ops.object.modifier_apply(modifier="Fewer")
    if body.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.shade_smooth()

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    _draw_fur(fine, body)
    return body


def _draw_fur(fine, body) -> None:
    picture = bpy.data.images.new("fur", PICTURE, PICTURE)
    material = bpy.data.materials.new("fur")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    fur = nodes.new("ShaderNodeTexImage")
    fur.image = picture
    nodes.active = fur
    body.data.materials.clear()
    body.data.materials.append(material)
    for polygon in body.data.polygons:
        polygon.material_index = 0

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    # The color alone, without any light. A metal has no color of that kind, so turn it off.
    for node in fine.data.materials[0].node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            for link in list(node.inputs["Metallic"].links):
                fine.data.materials[0].node_tree.links.remove(link)
            node.inputs["Metallic"].default_value = 0
    bpy.ops.object.select_all(action="DESELECT")
    fine.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True,
                        cage_extrusion=0.02, max_ray_distance=0.05, margin=6)
    material.node_tree.links.new(fur.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    picture.pack()
    bpy.data.objects.remove(fine)


def add_tusks(left: float = 1.0, right: float = 1.0, broken_at: float = 1.0):
    """Two curved teeth that come out of the lower jaw. The fur picture does not have them.

    left, right: how long they are. broken_at: which part of the right one is left.
    """
    around, along = 8, 9
    points, faces = [], []
    for side in (1, -1):
        first = len(points)
        root = Vector((0.045 * side, -0.70, -0.01 - FEET)) * SIZE
        size, end = (left, 1.0) if side == 1 else (right, broken_at)
        for i in range(along):
            part = i / (along - 1) * end
            turn = part * 1.9
            # Out of the mouth to the side, then up and a little back.
            middle = root + size * Vector((side * (0.018 + 0.075 * sin(turn * 0.8)), -0.02 - 0.03 * sin(turn), 0.115 * part ** 1.3))
            thick = (0.0155 * (1 - part) ** 0.6 + 0.0008) * size
            for k in range(around):
                angle = 2 * pi * k / around
                points.append(middle + Vector((cos(angle), sin(angle), 0)) * thick)
        for i in range(along - 1):
            for k in range(around):
                a, b = first + i * around + k, first + i * around + (k + 1) % around
                faces.append((a, b, b + around, a + around))
        faces.append(tuple(range(len(points) - around, len(points))))
    mesh = bpy.data.meshes.new("tusks")
    mesh.from_pydata(points, [], faces)
    tusks = bpy.data.objects.new("tusks", mesh)
    bpy.context.collection.objects.link(tusks)
    material = bpy.data.materials.new("tusks")
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = TUSK_COLOR
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    tusks.vertex_groups.new(name="head").add(range(len(points)), 1, "REPLACE")
    return tusks


def add_bones(body, *worn):
    """worn: the tusks and other things that already know their bone."""
    data = bpy.data.armatures.new("bones")
    armature = bpy.data.objects.new("bones", data)
    bpy.context.collection.objects.link(armature)
    choose(armature)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (parent, start, end) in BONES.items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = start, end
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    _give_to_bones(body)
    for item in (body, *worn):
        item.parent = armature
        item.modifiers.new("Bones", "ARMATURE").object = armature
    return armature


def _distance(point: Vector, start: Vector, end: Vector) -> float:
    way = end - start
    part = min(max((point - start).dot(way) / way.length_squared, 0), 1)
    return (point - start - way * part).length


# How thick the body is around a bone. A point belongs to the bone that it is deepest in.
THICK = {
    "hips": 0.22, "spine": 0.25, "chest": 0.26, "neck": 0.21, "head": 0.15, "tail": 0.035, "tail_end": 0.03,
    "ear": 0.05, "blade": 0.11, "arm": 0.09, "forearm": 0.055, "front_shin": 0.04, "front_hoof": 0.05,
    "thigh": 0.13, "calf": 0.075, "back_shin": 0.045, "back_hoof": 0.05,
}


def _give_to_bones(body) -> None:
    """Every point follows the bones near it. The closest four are enough for the graphics card."""
    groups = {name: body.vertex_groups.new(name=name) for name in BONES}
    shares = []
    for vertex in body.data.vertices:
        near = {}
        for name, (_, start, end) in BONES.items():
            side, _, part = name.partition("_")
            is_paired = side in ("left", "right")
            if is_paired and vertex.co.x * (1 if side == "left" else -1) < 0:
                continue  # legs never pull the other side
            thick = THICK[part if is_paired else name] * SIZE
            near[name] = (thick / max(_distance(vertex.co, start, end), 0.004)) ** 5
        shares.append(near)

    # Neighbours share their bones, so joints bend softly.
    neighbours = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbours[a].append(b)
        neighbours[b].append(a)
    shares = [{name: value / sum(near.values()) for name, value in near.items()} for near in shares]
    for _ in range(5):
        smoother = []
        for i, near in enumerate(shares):
            mixed = {name: value * 0.5 for name, value in near.items()}
            for other in neighbours[i]:
                for name, value in shares[other].items():
                    mixed[name] = mixed.get(name, 0) + value * 0.5 / len(neighbours[i])
            smoother.append(mixed)
        shares = smoother
    for i, near in enumerate(shares):
        best = sorted(near.items(), key=lambda pair: -pair[1])[:4]
        whole = sum(value for _, value in best)
        for name, value in best:
            if value / whole > 0.01:
                groups[name].add([i], value / whole, "REPLACE")

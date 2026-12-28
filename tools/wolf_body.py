"""Makes the wolf light enough for the game: fewer triangles, one picture for the body, fewer but bigger tufts of hair.

Used by convert_wolf.py inside Blender. The wolf faces -Y and Z is up, in meters.
"""
import random
import tempfile
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BODY_TRIANGLES = 13_000
EYE_TRIANGLES, TONGUE_TRIANGLES = 160, 220
PICTURE, HAIR_PICTURE = 2048, 1024  # pixels
ONE_TUFT_OF = 5  # the downloaded wolf has 31 600 tufts of hair, and every fifth is left
TUFT_SIZE = 1.75  # so they have to be bigger to cover the same skin
TUFT_LIFT = 0.55  # but they do not stand up that much higher

# Bones too small to be seen in the game. Their points follow the bone that they hang on.
NOT_NEEDED = (
    "fold_", "whisker_", "nostril_", "brow_", "cheek_", "masseter_", "snout_", "nose", "chin", "lip_lower", "lip_corner",
    "eye_", "eyelid_lower", "tongue_04", "tongue_05", "tongue_06",
)


def choose(*items) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for item in items:
        item.select_set(True)
    bpy.context.view_layer.objects.active = items[-1]


def load(source: str):
    """Returns the bones and the parts: body, eyes, tongue, hair."""
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    bpy.ops.import_scene.gltf(filepath=source)
    parts = {item.name: item for item in bpy.data.objects if item.type == "MESH"}
    bpy.data.objects.remove(parts.pop("Icosphere"))  # only shows bones in Blender
    armature = next(item for item in bpy.data.objects if item.type == "ARMATURE")
    for bone in armature.pose.bones:
        bone.custom_shape = None
    armature.animation_data.action = None
    for track in list(armature.animation_data.nla_tracks):
        armature.animation_data.nla_tracks.remove(track)
    armature.data.pose_position = "REST"
    return armature, parts


def drop_small_bones(armature, parts) -> None:
    heirs = {}
    for bone in armature.data.bones:
        if bone.name.startswith(NOT_NEEDED):
            heir = bone.parent
            while heir.name.startswith(NOT_NEEDED):
                heir = heir.parent
            heirs[bone.name] = heir.name
    for part in parts:
        groups = part.vertex_groups
        index_of = {group.name: group.index for group in groups}
        for name in heirs.values():
            if name not in index_of:
                index_of[name] = groups.new(name=name).index
        moved = {index_of[old]: index_of[new] for old, new in heirs.items() if old in index_of}
        for vertex in part.data.vertices:
            for share in list(vertex.groups):
                if share.group in moved and share.weight > 0:
                    groups[moved[share.group]].add([vertex.index], share.weight, "ADD")
        for name in heirs:
            if name in groups:
                groups.remove(groups[name])
    choose(armature)
    bpy.ops.object.mode_set(mode="EDIT")
    for name in heirs:
        armature.data.edit_bones.remove(armature.data.edit_bones[name])
    bpy.ops.object.mode_set(mode="OBJECT")
    for action in bpy.data.actions:
        for curve in list(action.fcurves):
            if any(f'"{name}"' in curve.data_path for name in heirs):
                action.fcurves.remove(curve)


def simplify(parts):
    """One light body with one picture. Every part takes its colors only from its own detailed one."""
    fine = [part for name, part in parts.items() if name != "Wolf_Fur"]
    light = []
    for part in fine:
        copy = part.copy()
        copy.data = part.data.copy()
        bpy.context.collection.objects.link(copy)
        count = BODY_TRIANGLES if part.name == "Wolf" else TONGUE_TRIANGLES if part.name == "Tongue" else EYE_TRIANGLES
        _use_fewer_triangles(copy, count)
        light.append(copy)
    fine, light = _split_by_material(fine), _split_by_material(light)
    choose(*light)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    material = _paint(fine, light)

    choose(*light)
    bpy.ops.object.join()
    body = bpy.context.object
    body.name = body.data.name = "body"
    body.data.materials.clear()
    body.data.materials.append(material)
    for polygon in body.data.polygons:
        polygon.material_index = 0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00005)  # where the parts meet
    bpy.ops.object.mode_set(mode="OBJECT")
    for part in fine:
        bpy.data.objects.remove(part)
    return body


def _use_fewer_triangles(part, count: int) -> None:
    choose(part)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00005)
    bpy.ops.object.mode_set(mode="OBJECT")
    fewer = part.modifiers.new("Fewer", "DECIMATE")
    fewer.ratio = count / len(part.data.polygons)
    bpy.ops.object.modifier_move_to_index(modifier="Fewer", index=0)
    bpy.ops.object.modifier_apply(modifier="Fewer")
    if part.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.shade_smooth()


def _split_by_material(parts) -> list:
    """In the same order for the detailed and the light ones."""
    split = []
    for part in parts:
        choose(part)
        before = set(bpy.data.objects)
        if len(part.data.materials) > 1:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.separate(type="MATERIAL")
            bpy.ops.object.mode_set(mode="OBJECT")
        pieces = [part, *(set(bpy.data.objects) - before)]
        split += sorted(pieces, key=lambda piece: piece.data.materials[0].name)
    return split


def _paint(fine, light):
    picture = bpy.data.images.new("wolf", PICTURE, PICTURE)
    material = bpy.data.materials.new("wolf")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    painted = nodes.new("ShaderNodeTexImage")
    painted.image = picture
    nodes.active = painted
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    for detailed in {part.data.materials[0] for part in fine}:
        # Only the color is needed, without bumps and shine. A metal has no color of that kind, so turn it off.
        parts, links = detailed.node_tree.nodes, detailed.node_tree.links
        surface = next(node for node in parts if node.type == "BSDF_PRINCIPLED")
        for link in list(links):
            if link.to_node == surface and link.to_socket.name != "Base Color":
                links.remove(link)
        surface.inputs["Metallic"].default_value = 0
        for node in list(parts):
            if node.type == "TEX_IMAGE" and "BaseColor" not in node.image.name:
                parts.remove(node)
    for item in bpy.data.objects:
        item.hide_render = item not in fine and item not in light
    for i, (detailed, part) in enumerate(zip(fine, light)):
        part.data.materials.clear()
        part.data.materials.append(material)
        choose(detailed, part)
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True, use_clear=i == 0,
                            cage_extrusion=0.012, max_ray_distance=0.03, margin=4)
    # A photograph takes five times less space as JPEG.
    file = Path(tempfile.mkdtemp()) / "wolf.jpg"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    picture.save(filepath=str(file), quality=92)
    painted.image = bpy.data.images.load(str(file))
    painted.image.pack()
    material.node_tree.links.new(painted.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    return material


def thin_out(hair, body, one_of):
    """one_of(root) says how many tufts there are for every one that is left. Makes them bigger and flat, and turns them to
    the light like the skin under them."""
    old = hair.data
    tufts = _tufts(old)
    random.Random(7).shuffle(tufts)
    picture_places, colors = {}, {}
    for loop in old.loops:
        picture_places[loop.vertex_index] = old.uv_layers[0].data[loop.index].uv.copy()
        colors[loop.vertex_index] = tuple(old.color_attributes[0].data[loop.index].color)
    skin = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())

    points, faces, came_from, normals = [], [], [], []
    for i, tuft in enumerate(tufts):
        if i % one_of(old.vertices[tuft[0]].co):
            continue
        rows = defaultdict(list)
        for index in tuft:
            rows[round(picture_places[index].y, 3)].append(index)
        ends = [sorted(rows[key], key=lambda i: picture_places[i].x) for key in sorted(rows, reverse=True)]
        if len(ends) < 2 or any(len(row) != 2 for row in ends):
            continue
        ends = [ends[0], ends[-1]]  # the roots and the tips
        root = (old.vertices[ends[0][0]].co + old.vertices[ends[0][1]].co) / 2
        _, up, _, _ = skin.find_nearest(root)
        first = len(points)
        for row in ends:
            for index in row:
                way = old.vertices[index].co - root
                lift = up * way.dot(up)
                points.append(root + (way - lift) * TUFT_SIZE + lift * TUFT_SIZE * TUFT_LIFT)
                came_from.append(index)
                normals.append(up)
        faces.append((first, first + 1, first + 3, first + 2))

    mesh = bpy.data.meshes.new("hair")
    mesh.from_pydata(points, [], faces)
    mesh.uv_layers.new(name="places")
    mesh.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    places, paint = mesh.uv_layers["places"], mesh.color_attributes["Color"]  # only now: a new layer moves the others
    for loop in mesh.loops:
        places.data[loop.index].uv = picture_places[came_from[loop.vertex_index]]
        paint.data[loop.index].color = colors[came_from[loop.vertex_index]]
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.normals_split_custom_set_from_vertices(normals)
    light = bpy.data.objects.new("hair", mesh)
    bpy.context.collection.objects.link(light)
    names = {group.index: group.name for group in hair.vertex_groups}
    groups = {name: light.vertex_groups.new(name=name) for name in names.values()}
    for i, index in enumerate(came_from):
        for share in old.vertices[index].groups:
            if share.weight > 0.01:
                groups[names[share.group]].add([i], share.weight, "REPLACE")
    mesh.materials.append(_hair_material(old.materials[0]))
    light.parent = body.parent
    light.modifiers.new("Bones", "ARMATURE").object = body.parent
    bpy.data.objects.remove(hair)
    return light


def _tufts(mesh) -> list[list[int]]:
    """Points that are joined by edges."""
    leader = list(range(len(mesh.vertices)))

    def find(i: int) -> int:
        while leader[i] != i:
            leader[i] = leader[leader[i]]
            i = leader[i]
        return i

    for edge in mesh.edges:
        a, b = find(edge.vertices[0]), find(edge.vertices[1])
        leader[a] = b
    tufts = defaultdict(list)
    for i in range(len(leader)):
        tufts[find(i)].append(i)
    return list(tufts.values())


def _hair_material(old):
    picture = next(node.image for node in old.node_tree.nodes if node.type == "TEX_IMAGE" and "Atlas" in node.image.name)
    picture.scale(HAIR_PICTURE, HAIR_PICTURE)
    picture.pack()
    material = bpy.data.materials.new("hair")
    material.use_nodes = True
    material.blend_method = "CLIP"
    nodes, links = material.node_tree.nodes, material.node_tree.links
    hair = nodes.new("ShaderNodeTexImage")
    hair.image = picture
    links.new(hair.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    links.new(hair.outputs["Alpha"], nodes["Principled BSDF"].inputs["Alpha"])
    return material

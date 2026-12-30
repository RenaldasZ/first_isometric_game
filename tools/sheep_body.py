"""Makes the sheep ready for the game: one smooth body with a smaller picture, and its bones.

Used by convert_sheep.py inside Blender. The sheep faces -Y, X is to its left and Z is up. Sizes are in map tiles.
"""
import bpy
from mathutils import Vector

from animal_bones import choose

SIZE = 0.29  # the back is 1.4 tiles high: every sheep of Polyphemus is like an ox
PICTURE = 1024  # pixels


def spot(x: float, y: float, z: float) -> Vector:
    """A place that was measured on the downloaded model."""
    return Vector((x, y, z)) * SIZE


# name: (parent, where it starts, where it ends)
BONES = {
    "hips": (None, spot(0, 1.90, 3.90), spot(0, 0.90, 3.90)),
    "spine": ("hips", spot(0, 0.90, 3.90), spot(0, -0.30, 3.80)),
    "chest": ("spine", spot(0, -0.30, 3.80), spot(0, -1.70, 3.60)),
    "neck": ("chest", spot(0, -1.70, 3.60), spot(0, -2.45, 4.35)),
    "neck_end": ("neck", spot(0, -2.45, 4.35), spot(0, -3.15, 5.10)),
    "head": ("neck_end", spot(0, -3.15, 5.10), spot(0, -4.50, 4.90)),
    "jaw": ("head", spot(0, -3.50, 4.72), spot(0, -4.50, 4.55)),
    "tail": ("hips", spot(0, 2.40, 3.98), spot(0, 2.90, 3.93)),
    "tail_end": ("tail", spot(0, 2.90, 3.93), spot(0, 3.35, 3.86)),
}
for _side, _x in (("left", 1), ("right", -1)):
    BONES |= {
        f"{_side}_ear": ("head", spot(0.44 * _x, -3.36, 5.44), spot(0.90 * _x, -3.46, 5.42)),
        f"{_side}_blade": ("chest", spot(0.45 * _x, -1.50, 3.70), spot(0.58 * _x, -2.10, 2.70)),
        f"{_side}_arm": (f"{_side}_blade", spot(0.58 * _x, -2.10, 2.70), spot(0.57 * _x, -1.55, 2.05)),
        f"{_side}_forearm": (f"{_side}_arm", spot(0.57 * _x, -1.55, 2.05), spot(0.56 * _x, -1.68, 1.05)),
        f"{_side}_front_shin": (f"{_side}_forearm", spot(0.56 * _x, -1.68, 1.05), spot(0.55 * _x, -1.74, 0.36)),
        f"{_side}_front_hoof": (f"{_side}_front_shin", spot(0.55 * _x, -1.74, 0.36), spot(0.54 * _x, -1.95, 0.01)),
        f"{_side}_thigh": ("hips", spot(0.55 * _x, 1.90, 3.20), spot(0.58 * _x, 1.35, 2.15)),
        f"{_side}_calf": (f"{_side}_thigh", spot(0.58 * _x, 1.35, 2.15), spot(0.60 * _x, 2.28, 1.35)),
        f"{_side}_back_shin": (f"{_side}_calf", spot(0.60 * _x, 2.28, 1.35), spot(0.61 * _x, 2.32, 0.42)),
        f"{_side}_back_hoof": (f"{_side}_back_shin", spot(0.61 * _x, 2.32, 0.42), spot(0.61 * _x, 2.12, 0.01)),
    }

# How thick the body is around a bone, in tiles.
THICK = {name: thick * SIZE for name, thick in {
    "hips": 1.00, "spine": 1.10, "chest": 1.10, "neck": 0.95, "neck_end": 0.75, "head": 0.50, "jaw": 0.13,
    "tail": 0.13, "tail_end": 0.13, "ear": 0.20, "blade": 0.50, "arm": 0.42, "forearm": 0.24, "front_shin": 0.14,
    "front_hoof": 0.20, "thigh": 0.60, "calf": 0.32, "back_shin": 0.15, "back_hoof": 0.20,
}.items()}


def load(source: str):
    """The body alone, standing still. Its old bones and movement are not needed."""
    for item in list(bpy.data.objects):
        bpy.data.objects.remove(item)
    bpy.ops.import_scene.gltf(filepath=source)
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.data.materials)
    place = body.matrix_world.copy()
    body.parent = None
    body.animation_data_clear()
    body.shape_key_clear()
    body.modifiers.clear()
    body.vertex_groups.clear()
    body.data.transform(place)
    body.matrix_world.identity()
    for item in list(bpy.data.objects):
        if item != body:
            bpy.data.objects.remove(item)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    for vertex in body.data.vertices:
        vertex.co = spot(*vertex.co)
    body.name = "sheep"
    return body


def make_smoother(body):
    """Four triangles instead of every one, so no corners are seen on the back and the neck."""
    choose(body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0002)
    bpy.ops.object.mode_set(mode="OBJECT")
    if body.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    smooth = body.modifiers.new("Smooth", "SUBSURF")
    smooth.levels = 1
    smooth.uv_smooth = "PRESERVE_BOUNDARIES"
    bpy.ops.object.modifier_apply(modifier="Smooth")
    bpy.ops.object.shade_smooth()
    _keep_only_color(body)
    return body


def _keep_only_color(body) -> None:
    """The game does not use the other pictures: how bumpy, how rough and how dark the corners are."""
    material = body.data.materials[0]
    material.name = "wool"
    links, shader = material.node_tree.links, next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    color = next(n for n in material.node_tree.nodes if n.type == "TEX_IMAGE" and any(
        link.from_node == n and link.to_socket == shader.inputs["Base Color"] for link in links))
    for node in list(material.node_tree.nodes):
        if node not in (shader, color) and node.type != "OUTPUT_MATERIAL":
            material.node_tree.nodes.remove(node)
    links.new(color.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Metallic"].default_value = 0
    shader.inputs["Roughness"].default_value = 0.9
    color.image.scale(PICTURE, PICTURE)
    color.image.pack()

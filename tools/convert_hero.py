"""Turn a Mixamo walking FBX into the game's hero model.

Run from the project root (Blender 4.2):
    blender -b --factory-startup --python tools/convert_hero.py -- Walking.fbx assets/models/hero.glb
"""
import sys

import bpy
from mathutils import Matrix

HEIGHT = 1.75  # in map tiles
KEEP_DETAIL = 0.3  # share of the triangles to keep
SKIN = (0.72, 0.43, 0.27, 1)
CLOTH = (0.03, 0.22, 0.33, 1)
CLOTH_FROM, CLOTH_TO = 0.36, 0.57  # as shares of the body height

source, target = sys.argv[sys.argv.index("--") + 1:]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=source)
armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH")
bones = armature.pose.bones
scene = bpy.context.scene


def bone(name):
    return bones[f"mixamorig:{name}"]


def set_rest(is_rest):
    armature.data.pose_position = "REST" if is_rest else "POSE"
    bpy.context.view_layer.update()


# --- Size: scale the whole character to the wanted height ---
set_rest(True)
heights = [(body.matrix_world @ v.co).z for v in body.data.vertices]
bottom, height = min(heights), max(heights) - min(heights)
armature.scale *= HEIGHT / height

# --- Color: paint by height, but keep the hands skin-colored ---
arm_groups = {g.index for g in body.vertex_groups if "Arm" in g.name or "Hand" in g.name}
colors = body.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
for vertex, z in zip(body.data.vertices, heights):
    share = (z - bottom) / height
    main_group = max(vertex.groups, key=lambda g: g.weight).group if vertex.groups else None
    is_cloth = CLOTH_FROM < share < CLOTH_TO and main_group not in arm_groups
    colors.data[vertex.index].color = CLOTH if is_cloth else SKIN
body.data.color_attributes.active_color = colors
bpy.context.view_layer.objects.active = body
for polygon in body.data.polygons:
    polygon.use_smooth = True

# --- Detail: fewer triangles, so many players can be on screen ---
decimate = body.modifiers.new("Decimate", "DECIMATE")
decimate.ratio = KEEP_DETAIL
bpy.ops.object.modifier_move_to_index(modifier="Decimate", index=0)
bpy.ops.object.modifier_apply(modifier="Decimate")

# --- Walk: remove the forward drift, so the game decides where the hero is ---
set_rest(False)
walk = armature.animation_data.action
walk.name = "walk"
first, last = (int(frame) for frame in walk.frame_range)
hips_path = bone("Hips").path_from_id("location")
for curve in walk.fcurves:
    if curve.data_path == hips_path:
        drift = curve.evaluate(last) - curve.evaluate(first)
        for key in curve.keyframe_points:
            key.co.y -= drift * (key.co.x - first) / (last - first)
        curve.update()

# The walk's closed hands are reused while standing.
scene.frame_set(first)
fingers = {
    b.name: b.matrix_basis.to_quaternion() for b in bones
    if "Hand" in b.name and not b.name.endswith("Hand")
}

# --- Idle: stand with lowered arms and breathe ---
idle = bpy.data.actions.new("idle")
armature.animation_data.action = idle
for b in bones:
    b.rotation_mode = "QUATERNION"
    b.matrix_basis = Matrix.Identity(4)
for name, rotation in fingers.items():
    bones[name].rotation_quaternion = rotation
bpy.context.view_layer.update()


def turn(b, degrees, axis):
    """Rotate a bone around an axis of the whole character."""
    pivot = Matrix.Translation(b.head)
    b.matrix = pivot @ Matrix.Rotation(degrees * 0.0174533, 4, axis) @ pivot.inverted() @ b.matrix
    bpy.context.view_layer.update()


turn(bone("LeftArm"), -27, "Z")
turn(bone("RightArm"), 27, "Z")
for frame, lean in ((1, 0), (30, 2.5), (60, 0)):
    for name in ("Spine1", "Spine2"):
        bone(name).rotation_quaternion = Matrix.Rotation(-lean * 0.0174533, 4, "X").to_quaternion()
    for b in bones:
        b.keyframe_insert("rotation_quaternion", frame=frame)
        b.keyframe_insert("location", frame=frame)

# --- Export both animations ---
for action in (walk, idle):
    track = armature.animation_data.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, 1, action)
armature.animation_data.action = None
bpy.ops.export_scene.gltf(
    filepath=target, export_format="GLB", export_animation_mode="NLA_TRACKS",
    export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_yup=True,
)
print("Triangles:", sum(len(p.vertices) - 2 for p in body.data.polygons))

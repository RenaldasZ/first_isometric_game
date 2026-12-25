"""Turn a Mixamo walking FBX into the game's hero model.

Run from the project root (Blender 4.2):
    blender -b --factory-startup --python tools/convert_hero.py -- Walking.fbx assets/models/hero.glb
"""
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.append(str(Path(__file__).parent))
from hero_outfit import dress  # noqa: E402

HEIGHT = 1.75  # in map tiles
KEEP_DETAIL = 1.0  # share of the triangles to keep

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

# --- Color: store where each point is; client/world/shaders.py paints clothes from this ---
arm_groups = {g.index for g in body.vertex_groups if "Arm" in g.name or "Hand" in g.name}
colors = body.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
for vertex, z in zip(body.data.vertices, heights):
    arm = sum(g.weight for g in vertex.groups if g.group in arm_groups)
    colors.data[vertex.index].color = ((z - bottom) / height, min(arm, 1), 0, 1)
body.data.color_attributes.active_color = colors
bpy.context.view_layer.objects.active = body
for polygon in body.data.polygons:
    polygon.use_smooth = True

# --- Detail: fewer triangles, so many players can be on screen ---
decimate = body.modifiers.new("Decimate", "DECIMATE")
decimate.ratio = KEEP_DETAIL
bpy.ops.object.modifier_move_to_index(modifier="Decimate", index=0)
bpy.ops.object.modifier_apply(modifier="Decimate")

# --- Hair and clothes: separate parts, so the game can leave some of them out ---
parts = dress(body, armature)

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

# --- Attacks: poses built from the idle one ---
X, Y, Z = "X", "Y", "Z"  # to the hero's left, up, forward
scene.frame_set(1)
standing = {b.name: b.matrix_basis.copy() for b in bones}


def make_attack(name, poses):
    """Create an animation from {frame: [(bone, degrees, axis), ...]}; an empty list is standing."""
    action = bpy.data.actions.new(name)
    armature.animation_data.action = action
    for frame, turns in poses.items():
        for b in bones:
            b.matrix_basis = standing[b.name]
        bpy.context.view_layer.update()
        for bone_name, degrees, axis in turns:
            turn(bone(bone_name), degrees, axis)
        for b in bones:
            b.keyframe_insert("rotation_quaternion", frame=frame)
            b.keyframe_insert("location", frame=frame)
    return action


# A quick stab with a long weapon.
stab_ready = [
    ("Spine", -12, Y), ("Spine1", -18, Y), ("RightArm", 38, X), ("RightForeArm", -75, X),
    ("LeftArm", -35, X), ("LeftForeArm", -35, X), ("Head", 25, Y),
    ("LeftUpLeg", -18, X), ("LeftLeg", 14, X), ("RightUpLeg", 10, X),
]
stab_hit = [
    ("Spine", 14, Y), ("Spine", 12, X), ("Spine1", 20, Y), ("RightArm", -72, X),
    ("RightForeArm", -8, X), ("LeftArm", 25, X), ("LeftForeArm", -30, X), ("Head", -28, Y),
    ("LeftUpLeg", -38, X), ("LeftLeg", 34, X), ("RightUpLeg", 24, X),
]
stab = make_attack("stab", {1: [], 5: stab_ready, 9: stab_hit, 12: stab_hit, 20: []})

# A slow blow from above with a heavy weapon.
smash_ready = [
    ("Spine", -14, X), ("Spine1", -12, X), ("RightArm", -165, X), ("RightForeArm", -45, X),
    ("LeftArm", -60, X), ("LeftForeArm", -40, X),
    ("LeftUpLeg", -15, X), ("LeftLeg", 15, X), ("RightUpLeg", 12, X),
]
smash_hit = [
    ("Spine", 24, X), ("Spine1", 22, X), ("RightArm", -75, X), ("RightForeArm", -10, X),
    ("LeftArm", 25, X), ("LeftForeArm", -25, X), ("Head", -25, X),
    ("LeftUpLeg", -35, X), ("LeftLeg", 32, X), ("RightUpLeg", 20, X),
]
smash = make_attack("smash", {1: [], 11: smash_ready, 15: smash_ready, 19: smash_hit, 24: smash_hit, 36: []})

# --- Export all animations ---
for action in (walk, idle, stab, smash):
    track = armature.animation_data.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, 1, action)
armature.animation_data.action = None
bpy.ops.export_scene.gltf(
    filepath=target, export_format="GLB", export_animation_mode="NLA_TRACKS",
    export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_yup=True,
)
for part in (body, *parts):
    print("Triangles:", part.name, sum(len(p.vertices) - 2 for p in part.data.polygons))

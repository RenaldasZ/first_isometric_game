"""Turn a Mixamo walking FBX into the game's hero model.

Run from the project root (Blender 4.2):
    blender -b --factory-startup --python tools/convert_hero.py -- Walking.fbx assets/models/hero.glb
"""
import sys
from math import cos, pi
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.append(str(Path(__file__).parent))
from hero_outfit import dress  # noqa: E402
from hero_poses import Poser  # noqa: E402

HEIGHT = 1.75  # in map tiles
KEEP_DETAIL = 1.0  # share of the triangles to keep

source, target = sys.argv[sys.argv.index("--") + 1:]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=source)
armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH")
bones = armature.pose.bones
scene = bpy.context.scene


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
hips_path = bones["mixamorig:Hips"].path_from_id("location")
for curve in walk.fcurves:
    if curve.data_path == hips_path:
        drift = curve.evaluate(last) - curve.evaluate(first)
        for key in curve.keyframe_points:
            key.co.y -= drift * (key.co.x - first) / (last - first)
        curve.update()

poser = Poser(armature, scene)

# The walk's closed hands are reused while standing.
scene.frame_set(first)
fingers = {
    b.name: b.matrix_basis.to_quaternion() for b in bones
    if "Hand" in b.name and not b.name.endswith("Hand")
}

# --- Standing with lowered arms: all other poses start from here ---
idle = poser.start_action("idle")
for b in bones:
    b.rotation_mode = "QUATERNION"
    b.matrix_basis = Matrix.Identity(4)
for name, rotation in fingers.items():
    bones[name].rotation_quaternion = rotation
bpy.context.view_layer.update()
poser.remember_standing()
LEFT_HANGS = (0.33, 0.83, 0.07)
RIGHT_HANGS = (-0.33, 0.83, 0.07)
poser.put_hand("Left", LEFT_HANGS, elbow=(0.3, 0, -1))
poser.put_hand("Right", RIGHT_HANGS, elbow=(-0.3, 0, -1))
poser.remember_standing()


def breathe(action, hold):
    for frame, lean in ((1, 0), (30, 2), (60, 0)):
        poser.pose(lean=lean, nod=lean / 2)
        hold()
        poser.save(frame)
    return action


breathe(idle, lambda: None)

# --- With a pitchfork: it stands on the ground beside the hero, held by the right hand ---
UPRIGHT = (0, 1, 0.02)
STAFF_HAND = (-0.34, 0.84, 0.20)


def hold_staff():
    poser.put_hand("Right", STAFF_HAND, UPRIGHT, elbow=(-0.5, 0, -1))


idle_armed = breathe(poser.start_action("idle_armed"), hold_staff)

# --- Running: players are too fast for a walk ---
def swing_both(phase):
    swing = cos(2 * pi * phase)
    poser.swing_arm("Left", 34 * swing - 12, 84)
    poser.swing_arm("Right", -34 * swing - 12, 84)


def swing_left(phase):
    """The right arm carries the pitchfork and hardly moves."""
    swing = cos(2 * pi * phase)
    poser.swing_arm("Left", 34 * swing - 12, 84)
    shoulder = poser.place("RightArm")
    poser.put_hand(
        "Right", shoulder + Vector((-0.10, -0.40, 0.16 - 0.03 * swing)), (0, 0.45, 0.9), elbow=(-0.5, 0, -1)
    )


run = poser.make_run("run", swing_both)
run_armed = poser.make_run("run_armed", swing_left)


# --- Work and fight: both hands on the shaft ---
def hold_shaft(hands):
    way = Vector(hands["right"]) - Vector(hands["left"])
    poser.put_hand("Right", hands["right"], tuple(way))
    poser.put_hand("Left", hands["left"], tuple(way))


# Raking ends as it starts, so several strokes in a row look like one movement.
rake_stance = {
    "yaw": 22, "twist": 0, "left_foot": (0.05, 0, -0.20), "right_foot": (0, 0, 0.24),
    "left_heel": 18, "right_heel": 0,
}
lifted = dict(rake_stance, hips=(0, -0.05, 0.02), lean=16, nod=22,
              right=(-0.03, 0.92, 0.52), left=(0.13, 1.10, 0.25))
reach_out = dict(rake_stance, hips=(0, -0.09, 0.12), lean=34, nod=30,
                 right=(-0.03, 0.75, 0.76), left=(0.11, 1.03, 0.47))
pulled = dict(rake_stance, hips=(0, -0.07, -0.05), lean=14, nod=26,
              right=(-0.03, 0.80, 0.42), left=(0.15, 1.08, 0.20))
rake = poser.make("rake", {1: lifted, 9: reach_out, 21: pulled, 29: lifted}, hold_shaft)

# A quick stab: step forward and push the pitchfork with the whole body.
guard = {
    "hips": (0, -0.06, 0), "yaw": -38, "lean": 4, "twist": 0, "nod": 4,
    "left_foot": (0, 0, 0.20), "right_foot": (-0.04, 0, -0.24), "left_heel": 0, "right_heel": 14,
    "right": (-0.22, 1.00, 0.00), "left": (-0.10, 1.07, 0.42),
}
stab_ready = dict(guard, hips=(0, -0.08, -0.09), lean=0, right=(-0.25, 1.02, -0.14), left=(-0.12, 1.09, 0.28))
stab_hit = dict(
    guard, hips=(0, -0.14, 0.16), yaw=-22, lean=14, left_foot=(0, 0, 0.42), right_heel=34,
    right=(-0.16, 1.06, 0.36), left=(-0.07, 1.10, 0.76),
)
stab = poser.make("stab", {1: guard, 5: stab_ready, 9: stab_hit, 12: stab_hit, 20: guard}, hold_shaft)


# Taking the pitchfork from the wall.
def hold_one(hands):
    poser.put_hand("Right", hands["right"], UPRIGHT, elbow=(-0.6, -0.3, -1))


rest = {
    "hips": (0, 0, 0), "yaw": 0, "lean": 0, "twist": 0, "nod": 0, "left_foot": (0, 0, 0),
    "right_foot": (0, 0, 0), "left_heel": 0, "right_heel": 0, "left": LEFT_HANGS, "right": RIGHT_HANGS,
}
touch = dict(rest, hips=(0, -0.03, 0.08), yaw=12, twist=10, lean=16, right_foot=(0, 0, 0.20), left_heel=12,
             left_foot=(0, 0, -0.04), right=(-0.12, 0.84, 0.60))
take = poser.make(
    "take", {1: rest, 9: touch, 12: touch, 22: dict(rest, right=STAFF_HAND)}, hold_one
)

# A slow blow from above with a heavy weapon, for the cyclops.
def hold_apart(hands):
    poser.put_hand("Right", hands["right"], elbow=(-1, 0.2, 0.1))
    poser.put_hand("Left", hands["left"])


smash_ready = dict(rest, hips=(0, -0.04, -0.07), lean=-14, twist=-16, nod=-4, left_foot=(0, 0, 0.12),
                   right_foot=(0, 0, -0.12), right=(-0.36, 1.78, -0.10), left=(0.26, 1.26, 0.40))
smash_hit = dict(rest, hips=(0, -0.13, 0.12), lean=36, twist=14, nod=10, left_foot=(0, 0, 0.34),
                 right_foot=(0, 0, -0.18), right_heel=26, right=(-0.12, 0.86, 0.66), left=(0.42, 0.90, -0.02))
smash_lift = dict(rest, hips=(0, -0.02, -0.04), lean=-5, twist=-10, nod=0, right=(-0.42, 1.28, 0.34),
                  left=(0.32, 1.02, 0.28))
smash = poser.make("smash", {
    1: rest, 6: smash_lift, 11: smash_ready, 15: smash_ready, 19: smash_hit, 24: smash_hit, 36: rest,
}, hold_apart)

# --- Export all animations ---
for action in (walk, idle, idle_armed, run, run_armed, stab, smash, rake, take):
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

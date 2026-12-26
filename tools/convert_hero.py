"""Turn a Mixamo walking FBX into the game's hero model.

Run from the project root (Blender 4.2):
    blender -b --factory-startup --python tools/convert_hero.py -- Walking.fbx assets/models/hero.glb
"""
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from hero_moves import REST, breathe, make_moves  # noqa: E402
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

moves = make_moves(poser, first)


# --- With a club: it hangs from the right hand ---
def tilted(degrees):
    """The direction of a club: 0 = upright, 90 = forward. The same tilts are in client/world/looks.py."""
    return (0, cos(radians(degrees)), sin(radians(degrees)))


def hold_club():
    poser.put_hand("Right", (-0.34, 0.875, 0.10), tilted(125), elbow=(-0.3, 0, -1))


idle_club = breathe(poser, "idle_club", hold_club)
# Only the cyclops walks, so the walk needs a closed hand too.
for name, fist in poser.fists.items():
    if name.startswith("mixamorig:Right"):
        path = bones[name].path_from_id("rotation_quaternion")
        for curve in walk.fcurves:
            if curve.data_path == path:
                for key in curve.keyframe_points:
                    key.co.y = fist[curve.array_index]
                curve.update()

# A slow blow from above with a heavy weapon, for the cyclops.
def hold_apart(hands):
    poser.put_hand("Right", hands["right"], tilted(hands["tilt"]), elbow=(-1, 0.2, 0.1))
    poser.put_hand("Left", hands["left"])


smash_ready = dict(REST, hips=(0, -0.04, -0.07), lean=-14, twist=-16, nod=-4, left_foot=(0, 0, 0.12),
                   right_foot=(0, 0, -0.12), right=(-0.36, 1.78, -0.10), left=(0.42, 1.02, 0.08), tilt=-35)
smash_hit = dict(REST, hips=(0, -0.13, 0.12), lean=36, twist=14, nod=10, left_foot=(0, 0, 0.34),
                 right_foot=(0, 0, -0.18), right_heel=26, right=(-0.12, 0.885, 0.645),
                 left=(0.42, 0.90, -0.02), tilt=105)
smash_lift = dict(REST, hips=(0, -0.02, -0.04), lean=-5, twist=-10, nod=0, right=(-0.42, 1.28, 0.34),
                  left=(0.38, 0.95, 0.10), tilt=45)
hanging = dict(REST, right=(-0.34, 0.875, 0.10), tilt=125)
smash = poser.make("smash", {
    1: hanging, 6: smash_lift, 11: smash_ready, 15: smash_ready, 19: smash_hit, 24: smash_hit, 36: hanging,
}, hold_apart)

# --- Export all animations ---
order = (
    walk, moves["idle"], moves["idle_armed"], idle_club, moves["run"], moves["run_armed"], moves["stab"], smash,
    moves["rake"], moves["take"], moves["pick"],
)
for action in order:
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

"""Turn a Mixamo walking FBX into the game's hero model.

The heads are made with the free add-on MPFB, see convert_heroine.py.

Run from the project root (Blender 4.2 or 5.3 with MPFB):
    blender -b --python tools/convert_hero.py -- Walking.fbx assets/models/hero.glb
"""
import sys
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.append(str(Path(__file__).parent))
import hero_catch  # noqa: E402
import hero_leap  # noqa: E402
import hero_skills  # noqa: E402
import hero_torch  # noqa: E402
import hero_wave  # noqa: E402
from export_model import curves_of, export  # noqa: E402
from hero_moves import HIS_SWORD_RUN, REST, breathe, make_moves  # noqa: E402
from hero_outfit import dress  # noqa: E402
from hero_poses import Poser  # noqa: E402
from hero_work import rake_strongly  # noqa: E402
from new_heads import add_heads  # noqa: E402

HEIGHT = 1.75  # in map tiles
KEEP_DETAIL = 1.0  # share of the triangles to keep

source, target = sys.argv[sys.argv.index("--") + 1:]

for item in list(bpy.data.objects):
    bpy.data.objects.remove(item)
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
parts += add_heads(body, armature)

# --- Walk: remove the forward drift, so the game decides where the hero is ---
set_rest(False)
walk = armature.animation_data.action
walk.name = "walk"
first, last = (int(frame) for frame in walk.frame_range)
hips_path = bones["mixamorig:Hips"].path_from_id("location")
for curve in curves_of(walk):
    if curve.data_path == hips_path:
        drift = curve.evaluate(last) - curve.evaluate(first)
        for key in curve.keyframe_points:
            key.co.y -= drift * (key.co.x - first) / (last - first)
        curve.update()

TOES_OUT = 18  # degrees; his feet were made pointing outward from their bones
for item in (body, *parts):  # nobody looks at them now, and without them everything is much quicker
    item.hide_viewport = True
poser = Poser(armature, scene, toes_out=TOES_OUT)
poser.shaft_slants, poser.sword_slants = 28, 48  # his hands are big, so bent wrists would be seen

moves = make_moves(poser, first, rake_strongly, HIS_SWORD_RUN)


# --- With a club: it hangs from the right hand ---
def tilted(degrees):
    """The direction of a club: 0 = upright, 90 = forward."""
    return (0, cos(radians(degrees)), sin(radians(degrees)))


def hold_club():
    poser.put_hand("Right", (-0.34, 0.875, 0.10), tilted(125), elbow=(-0.3, 0, -1))


idle_club = breathe(poser, "idle_club", hold_club)


def walk_with_club():
    """Only the cyclops walks. His legs are from the walk; the arm carries the club and swings with its weight."""
    armature.animation_data.action = walk
    poses = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        poses.append({b.name: b.matrix_basis.copy() for b in bones})
    armature.animation_data.action = None
    action = poser.start_action("walk")
    for i, pose in enumerate(poses):
        for b in bones:
            b.matrix_basis = pose[b.name]
        bpy.context.view_layer.update()
        swing = poser.place("LeftFoot").z - poser.place("RightFoot").z  # the arm goes together with the other leg
        shoulder = poser.place("RightArm")
        poser.put_hand(
            "Right", shoulder + Vector((-0.13, -0.50, 0.06 + 0.22 * swing)), tilted(122 - 22 * swing),
            elbow=(-0.4, 0, -1),
        )
        poser.save(first + i)
    return action


walk.name = "walk_of_mixamo"
walk = walk_with_club()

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


# A blow to the ground with both hands, and a roar with the arms wide open. Also for the cyclops.
def hold_both(hands):
    """closed: 1 = the left hand is on the club too, 0 = it is free."""
    way = Vector(tilted(hands["tilt"]))
    right = Vector(hands["right"])
    poser.put_hand("Right", hands["right"], tuple(way), elbow=(-1, 0.1, 0.1))
    place = tuple(Vector(hands["left"]).lerp(right - way * 0.095, hands["closed"]))
    poser.put_hand("Left", place, elbow=(1, 0.1, 0.1))
    if hands["closed"] > 0:
        stick = poser.thumb_way("Left").lerp(way, hands["closed"])
        poser.put_hand("Left", place, tuple(stick), elbow=(1, 0.1, 0.1), closed=hands["closed"], thumb=1)


slam_high = dict(REST, hips=(0, 0.0, -0.08), lean=-20, nod=-14, left_foot=(0.06, 0, 0.12), right_foot=(-0.06, 0, -0.10),
                 right=(-0.06, 1.88, -0.08), tilt=-50, closed=1)
slam_lift = dict(REST, hips=(0, -0.05, 0), lean=4, nod=0, right=(-0.08, 1.30, 0.42), tilt=30, closed=1)
slam_hit = dict(REST, hips=(0, -0.30, 0.10), lean=62, nod=-8, left_foot=(0.10, 0, 0.34), right_foot=(-0.10, 0, -0.20),
                right_heel=24, right=(-0.05, 0.62, 0.58), tilt=125, closed=1)
resting = dict(hanging, closed=0)
slam = poser.make("slam", {
    1: resting, 8: slam_lift, 16: slam_high, 27: slam_high, 32: slam_hit, 40: slam_hit, 52: resting,
}, hold_both)

roar_in = dict(REST, hips=(0, -0.10, 0.02), lean=24, nod=22, right=(-0.38, 0.95, 0.28), left=(0.38, 0.95, 0.28),
               tilt=110, closed=0)
roar_out = dict(REST, hips=(0, -0.06, 0.02), lean=-20, nod=-26, left_foot=(0.12, 0, 0.06), right_foot=(-0.12, 0, -0.04),
                right=(-0.66, 1.22, 0.02), left=(0.68, 1.24, 0.04), tilt=80, closed=0)
roar_shake = dict(roar_out, twist=7, lean=-23)
roar_back = dict(roar_out, twist=-7, lean=-18)
roar = poser.make("roar", {
    1: resting, 9: roar_in, 15: roar_out, 20: roar_shake, 25: roar_back, 30: roar_shake, 34: roar_out, 43: resting,
}, hold_both)

# --- Export all animations ---
of_players = (
    "idle", "idle_armed", "run", "run_armed", "stab", "stab_again", "idle_axe", "run_axe", "chop", "idle_swords", "run_swords",
    "cut_right", "cut_left", "rake", "take", "pick", "grab", "swept", "blow", "blow_swords", "gather", "gather_swords", "wax", "wax_swords", "heave", "lift", "lift_swords", "die",
    *hero_skills.NAMES, *hero_wave.NAMES, *hero_leap.NAMES, *hero_catch.NAMES, *hero_torch.NAMES,
)
for item in (body, *parts):
    item.hide_viewport = False
order = (walk, idle_club, *(moves[name] for name in of_players), smash, slam, roar)
export(armature, order, target)
for part in (body, *parts):
    print("Triangles:", part.name, sum(len(p.vertices) - 2 for p in part.data.polygons))

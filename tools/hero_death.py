"""How everyone falls: the blow throws the body back, the knees give way, and then it topples to the ground.

Used by hero_moves.py inside Blender. Unlike other poses, these are made of angles: in a fall the feet do not
stay in one place, so what touches the ground is found here for every frame.
"""
from math import cos, radians, sin

from hero_poses import Poser, _mix, update
from mathutils import Matrix, Vector

KNEES_LAND, CHEST_LANDS, END = 25, 54, 62  # frames; client/world/character.py knows the same moments
# How thick the body is around these joints, in map tiles. The lowest one lies on the ground.
THICKNESS = {
    "LeftToeBase": 0.022, "RightToeBase": 0.022, "LeftFoot": 0.045, "RightFoot": 0.045,
    "LeftLeg": 0.060, "RightLeg": 0.060, "Hips": 0.115, "Spine2": 0.125,
}

# lean: hips and with them the whole trunk; bend: the back; turn: around the vertical line; roll: to the right side.
# thighs and shins: 0 = straight down, 90 = forward, -90 = back. apart: thighs to the sides.
# heels: how far they are lifted, up to 150 when the top of the foot lies on the ground. Pairs are left, right.
# Hands are measured from the shoulders: left, up, forward.
STANDS = {
    "lean": 0, "bend": 0, "turn": 0, "roll": 0, "twist": 0, "nod": 0, "face_aside": 0,
    "thighs": (1, 1), "shins": (-1, -1), "apart": (2, 2), "heels": (0, 0),
    "left": (0.12, -0.56, 0.07), "right": (-0.12, -0.56, 0.07),
}
THROWN_BACK = dict(
    STANDS, lean=-9, bend=-14, twist=-10, nod=-16, thighs=(16, -8), shins=(-4, -22), heels=(0, 14),
    left=(0.26, -0.30, 0.30), right=(-0.34, -0.34, 0.10),
)
HOLDS_WOUND = dict(
    STANDS, lean=16, bend=26, twist=8, nod=16, thighs=(34, 12), shins=(-22, -38), heels=(8, 26), apart=(5, 5),
    left=(-0.14, -0.30, 0.20), right=(-0.20, -0.52, 0.12),
)
KNEES_DOWN = dict(
    HOLDS_WOUND, lean=12, bend=22, turn=8, thighs=(6, 0), shins=(-84, -86), heels=(72, 76), apart=(9, 9), nod=10,
    right=(-0.18, -0.54, 0.05),
)
SINKS = dict(KNEES_DOWN, lean=17, bend=32, turn=12, thighs=(24, 20), shins=(-88, -89), nod=30, heels=(84, 88))
LOOKS_UP = dict(KNEES_DOWN, lean=2, bend=2, turn=20, thighs=(12, 8), shins=(-88, -89), nod=-20, twist=-4, heels=(84, 88),
                left=(-0.06, -0.36, 0.20), right=(-0.20, -0.53, -0.02))
TIPS = dict(LOOKS_UP, lean=30, bend=12, turn=44, roll=6, thighs=(-20, -24), shins=(-89, -90), nod=4, heels=(100, 104),
            left=(0.05, -0.44, 0.20), right=(-0.24, -0.44, 0.10))
LIES = dict(
    LOOKS_UP, lean=88, bend=2, turn=62, roll=5, twist=5, nod=-4, face_aside=62, thighs=(-84, -88), shins=(-90, -92),
    apart=(20, 5), heels=(142, 150), left=(0.30, -0.10, 0.16), right=(-0.14, -0.10, 0.44),
)
BOUNCES = dict(LIES, lean=85, bend=-5, nod=-10)
KEYS = {
    1: STANDS, 5: THROWN_BACK, 14: HOLDS_WOUND, KNEES_LAND: KNEES_DOWN, 30: SINKS, 40: LOOKS_UP, 46: TIPS,
    CHEST_LANDS: LIES, 57: BOUNCES, END: LIES,
}
FASTER = {KNEES_LAND, CHEST_LANDS}  # a fall gets faster until it is stopped


def die(poser: Poser) -> object:
    action = poser.start_action("die")
    frames = sorted(KEYS)
    held = None  # the place of what must not slide: first the toes, then the knees
    for frame in range(1, END + 1):
        before = max(f for f in frames if f <= frame)
        after = min(f for f in frames if f >= frame)
        part = (frame - before) / (after - before) if after > before else 0
        part = part ** 1.8 if after in FASTER else part * part * (3 - 2 * part)
        _take_pose(poser, {k: _mix(KEYS[before][k], KEYS[after][k], part) for k in KEYS[before]})
        joints = ("LeftToeBase", "RightToeBase") if frame <= KNEES_LAND else ("LeftLeg", "RightLeg")
        if frame == KNEES_LAND + 1:
            held = knees
        now = _middle(poser, joints)
        held = held or now
        lowest = min(poser.place(name).y - thick for name, thick in THICKNESS.items())
        poser.shift_hips((held.x - now.x, -lowest, held.z - now.z))
        knees = _middle(poser, ("LeftLeg", "RightLeg"))
        poser.save(frame)
    return action


def _middle(poser: Poser, joints) -> Vector:
    return (poser.place(joints[0]) + poser.place(joints[1])) / 2


def _take_pose(poser: Poser, pose: dict) -> None:
    poser.stand()
    poser.turn("Hips", pose["lean"], "X")
    poser.turn("Hips", pose["roll"], "Z")
    for i, side in enumerate(("Left", "Right")):
        _put_leg(poser, side, pose["thighs"][i], pose["shins"][i], pose["apart"][i], pose["heels"][i])
    along = Matrix.Rotation(radians(pose["lean"]), 3, "X") @ Vector((0, 1, 0))  # from the hips to the head
    for name, share in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25)):
        poser.turn(name, pose["bend"] * share, "X")
        poser.turn(name, pose["twist"] * share, along)
    for name in ("Neck", "Head"):
        poser.turn(name, pose["nod"] * 0.5, "X")
        poser.turn(name, pose["face_aside"] * 0.5, along)
    flat = pose["lean"] / 90  # lying down, the elbows are at the sides
    for side, out in (("Left", 1), ("Right", -1)):
        place = poser.place(f"{side}Arm") + Vector(pose[side.lower()])
        elbow = Vector((0.8 * out, -0.5, -0.5)).lerp(Vector((out, 0.25, -0.2)), flat)
        poser.put_hand(side, tuple(place), elbow=elbow)
    hips = poser.bone("Hips")
    pivot = Matrix.Translation(hips.head)
    hips.matrix = pivot @ Matrix.Rotation(radians(pose["turn"]), 4, "Y") @ pivot.inverted() @ hips.matrix
    update()


def _put_leg(poser: Poser, side: str, thigh: float, shin: float, apart: float, heel: float) -> None:
    hip, knee, ankle = (poser.place(f"{side}{name}") for name in ("UpLeg", "Leg", "Foot"))
    out = sin(radians(apart)) * (1 if side == "Left" else -1)

    def way(angle: float) -> Vector:
        return Vector((out, -cos(radians(angle)), sin(radians(angle)))).normalized()

    target = hip + way(thigh) * (knee - hip).length + way(shin) * (ankle - knee).length
    poser._bend(f"{side}Leg", target, Vector((out * 0.5, 0.0, 1)) if thigh > -45 else Vector((out * 0.5, -1, 0.3)))
    poser._turn_foot(side, heel, Matrix.Identity(3))
    poser.turn(f"{side}ToeBase", -min(heel, 60) * max(0, 1 - max(heel - 90, 0) / 50), "X")

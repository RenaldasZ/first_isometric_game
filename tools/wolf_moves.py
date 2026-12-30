"""The movements of the wolf. Most of them came with the model. The leap, being hurt and falling are new:
they go through moments of the old ones, for example the leap flies in the most stretched moment of the run.

Used by convert_wolf.py inside Blender. The wolf faces -Y and Z is up, in meters. Turns are in degrees:
nod = nose down, tilt = roll to its left side, turn = nose to its left.
"""
from dataclasses import dataclass, field
from math import radians

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

FPS = 30
KEPT = {  # name in the downloaded file: (name in the game, first and last frame or nothing for all of them)
    "01_Idle": ("idle", None), "02_Walk": ("walk", None), "03_Trot": ("trot", None), "04_Gallop": ("run", None),
    "05_Sniff": ("sniff", None), "08_Howl": ("howl", None), "09_Snarl": ("snarl", None),
    "10_Bite": ("bite", (8, 44)),  # without waiting before it
}
MIDDLE = Vector((0, 0.1, 0.6))  # the whole body turns around this place
PAWS = ("fingers_L", "fingers_R", "toes_L", "toes_R")

Pose = dict[str, tuple[Vector, Quaternion]]  # how every bone is moved and turned compared with the rest


@dataclass
class Moment:
    """at: seconds. mix: how much of which old movement, as (name, frame): share. turns: (nod, tilt, turn) added to a bone.

    up: how high the lowest paw is above the ground.
    """

    at: float
    mix: dict[tuple[str, int], float]
    turns: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    body: tuple[float, float, float] = (0, 0, 0)
    up: float = 0.0
    forward: float = 0.0


def rotation(nod: float, tilt: float, turn: float) -> Matrix:
    return Euler((radians(nod), radians(tilt), radians(turn)), "YXZ").to_matrix()


def neck(nod: float, turn: float = 0.0, tilt: float = 0.0) -> dict:
    """The neck bends as a whole, not in one place."""
    return {name: (nod / 4, tilt / 4, turn / 4) for name in ("neck_01", "neck_02", "neck_03", "head")}


STAND, SNARL, CROUCH = ("idle", 1), ("snarl", 1), ("lie", 100)
PUSH, FLY, LAND, GATHER = ("run", 4), ("run", 7), ("run", 9), ("run", 13)
JAW_OPEN = {"jaw": (20, 0, 0)}

LEAP = [  # it is in the air from 0.30 to 0.70
    Moment(0.00, {SNARL: 1}),
    Moment(0.20, {SNARL: 0.62, CROUCH: 0.38}, turns=neck(-10), forward=-0.05),
    Moment(0.33, {PUSH: 1}, body=(-20, 0, 0), turns=neck(4) | {"jaw": (6, 0, 0)}),
    Moment(0.50, {FLY: 1}, body=(-6, 0, 0), up=0.34, turns=neck(-6) | JAW_OPEN),
    Moment(0.68, {LAND: 1}, body=(12, 0, 0), up=0.04, turns=neck(-4) | JAW_OPEN),
    Moment(0.80, {GATHER: 0.8, SNARL: 0.2}, body=(4, 0, 0), turns=neck(6)),
    Moment(1.00, {SNARL: 0.8, CROUCH: 0.2}),
    Moment(1.15, {SNARL: 1}),
]
HURT = [
    Moment(0.00, {SNARL: 1}),
    Moment(0.10, {SNARL: 0.75, CROUCH: 0.25}, forward=-0.05, body=(0, 4, 0),
           turns=neck(-26, turn=30, tilt=16) | {"jaw": (12, 0, 0), "spine_03": (0, 0, 8), "tail_01": (30, 0, 0)}),
    Moment(0.22, {SNARL: 0.80, CROUCH: 0.20}, forward=-0.04, turns=neck(-8, turn=14)),
    Moment(0.45, {SNARL: 1}),
]
# It lies on its left side: the left legs are pressed to the body by the ground, the right ones hang down to it.
_ON_SIDE = {
    "thigh_L": (-10, 14, 0), "upperarm_L": (-8, 12, 0), "thigh_R": (8, -20, 0), "upperarm_R": (6, -18, 0),
    "tail_01": (0, 0, -16), "tail_03": (0, 0, -10), "tail_05": (0, 0, -6),
}
DIE = [
    Moment(0.00, {SNARL: 1}),
    Moment(0.14, {SNARL: 0.8, CROUCH: 0.2}, turns=neck(-30, turn=20) | JAW_OPEN),
    Moment(0.44, {STAND: 0.30, CROUCH: 0.70}, body=(5, 8, 0), turns=neck(16, turn=-6) | {"jaw": (8, 0, 0)}),
    Moment(0.68, {STAND: 0.12, CROUCH: 0.88}, body=(2, 40, 0), turns=neck(6, turn=-14) | _ON_SIDE),
    Moment(0.96, {STAND: 0.62, CROUCH: 0.38}, body=(0, 90, 0), turns=neck(8, turn=24) | _ON_SIDE),
    Moment(1.10, {STAND: 0.82, CROUCH: 0.18}, body=(0, 86, 0), turns=neck(6, turn=12) | _ON_SIDE | {"jaw": (6, 0, 0)}),
    Moment(1.32, {STAND: 0.86, CROUCH: 0.14}, body=(0, 88, 0), turns=neck(10, turn=22) | _ON_SIDE | {"jaw": (8, 0, 0)}),
    Moment(1.60, {STAND: 0.86, CROUCH: 0.14}, body=(0, 88, 0), turns=neck(10, turn=22) | _ON_SIDE | {"jaw": (8, 0, 0)}),
]

# Lycaon was a man once. He stands up on his hind legs, and falls down on his front paws with all his weight.
_LEGS_UNDER = {"thigh_L": (34, 0, 0), "thigh_R": (30, 0, 0), "shin_L": (8, 0, 0), "shin_R": (8, 0, 0)}
_ARMS_HANG = {
    "upperarm_L": (24, 0, 0), "upperarm_R": (14, 0, 0), "forearm_L": (-30, 0, 0), "forearm_R": (-20, 0, 0),
    "hand_L": (30, 0, 0), "hand_R": (30, 0, 0),
}
REAR = [  # he is up from 0.85 to 1.35 and hits the ground at 1.62
    Moment(0.00, {SNARL: 1}),
    Moment(0.35, {SNARL: 0.5, CROUCH: 0.5}, body=(4, 0, 0), turns=neck(10)),
    Moment(0.85, {STAND: 1}, body=(-58, 0, 0), turns=neck(10) | _LEGS_UNDER | _ARMS_HANG | {"jaw": (14, 0, 0)}),
    Moment(1.30, {STAND: 1}, body=(-64, 0, 0), turns=neck(4) | _LEGS_UNDER | _ARMS_HANG | JAW_OPEN),
    Moment(1.62, {SNARL: 0.7, CROUCH: 0.3}, body=(4, 0, 0), turns=neck(8) | JAW_OPEN),
    Moment(1.80, {SNARL: 0.62, CROUCH: 0.38}, turns=neck(4) | {"jaw": (10, 0, 0)}),
    Moment(2.20, {SNARL: 1}),
]
# Beaten, he does not fall. He lies down, and then looks aside, into the depth of the forest.
YIELD = [
    Moment(0.00, {SNARL: 1}),
    Moment(0.20, {SNARL: 0.8, CROUCH: 0.2}, turns=neck(-24, turn=18) | JAW_OPEN),
    Moment(0.70, {STAND: 0.5, CROUCH: 0.5}, body=(6, 5, 0), turns=neck(20)),
    Moment(1.30, {CROUCH: 1}, turns=neck(34) | {"jaw": (6, 0, 0)}),
    Moment(2.40, {CROUCH: 1}, turns=neck(30) | {"jaw": (6, 0, 0)}),
    Moment(3.40, {CROUCH: 1}, turns=neck(-4, turn=58)),
    Moment(5.00, {CROUCH: 1}, turns=neck(-6, turn=62)),
]


class Mover:
    def __init__(self, armature, body, old: dict) -> None:
        self.armature, self.body, self.old = armature, body, old
        self.bones = armature.pose.bones
        self.rest = {bone.name: bone.matrix_local.to_3x3() for bone in armature.data.bones}
        self.paws_stand = {name: armature.data.bones[name].head_local.z for name in PAWS}

    def _look_up(self, name: str, frame: int) -> Pose:
        self.armature.animation_data.action = self.old[name]
        bpy.context.scene.frame_set(frame)
        return {bone.name: (bone.location.copy(), bone.rotation_quaternion.copy()) for bone in self.bones}

    def _pose_at(self, moment: Moment) -> Pose:
        parts = [(self._look_up(*which), share) for which, share in moment.mix.items()]
        pose = {}
        for bone in self.bones:
            place, turn, whole = Vector(), None, 0.0
            for part, share in parts:
                whole += share
                place += part[bone.name][0] * share
                turn = part[bone.name][1] if turn is None else turn.slerp(part[bone.name][1], share / whole)
            if bone.name in moment.turns:
                rest = self.rest[bone.name]
                turn = (rest.inverted() @ rotation(*moment.turns[bone.name]) @ rest).to_quaternion() @ turn
            pose[bone.name] = (place, turn)
        whole_turn, rest = rotation(*moment.body), self.rest["root"]
        shift = MIDDLE - whole_turn @ MIDDLE + Vector((0, -moment.forward, 0))
        pose["root"] = (rest.inverted() @ shift, (rest.inverted() @ whole_turn @ rest).to_quaternion())
        return pose

    def make(self, name: str, moments: list[Moment], lies_down: bool = False):
        """Goes through all the moments without stopping at them."""
        poses = [self._pose_at(moment) for moment in moments]
        for before, pose in zip(poses, poses[1:]):
            for bone, (_, turn) in pose.items():
                if before[bone][1].dot(turn) < 0:
                    turn.negate()
        times = [moment.at for moment in moments]
        action = bpy.data.actions.new(name)
        self.armature.animation_data.action = action
        for frame in range(round(times[-1] * FPS) + 1):
            shares = through(times, frame / FPS)
            up = sum(share * moment.up for share, moment in zip(shares, moments))
            for bone in self.bones:
                bone.location = sum((pose[bone.name][0] * share for share, pose in zip(shares, poses)), Vector())
                turn = Quaternion((0, 0, 0, 0))
                for share, pose in zip(shares, poses):
                    turn = turn + pose[bone.name][1] * share
                bone.rotation_quaternion = turn.normalized()
            self._put_on_ground(max(up, 0.0), lies_down)
            for bone in self.bones:
                bone.keyframe_insert("location", frame=frame + 1)
                bone.keyframe_insert("rotation_quaternion", frame=frame + 1)
        for curve in action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
        return action

    def _put_on_ground(self, up: float, lies_down: bool) -> None:
        bpy.context.view_layer.update()
        if lies_down:
            seen = self.body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            heights = sorted(vertex.co.z for vertex in seen.data.vertices)
            lowest = heights[len(heights) // 300]  # the tip of an ear may sink into the ground
        else:
            lowest = min(self.bones[name].head.z - self.paws_stand[name] for name in PAWS)
        self.bones["root"].location += self.rest["root"].inverted() @ Vector((0, 0, up - lowest))


def through(times: list[float], now: float) -> list[float]:
    """How much of every moment there is now. The speed never jumps: it is the same before and after a moment."""
    shares = [0.0] * len(times)
    i = next((i for i in range(len(times) - 1) if now <= times[i + 1]), len(times) - 2)
    length = times[i + 1] - times[i]
    part = min(max((now - times[i]) / length, 0), 1)
    shares[i] += 2 * part**3 - 3 * part**2 + 1
    shares[i + 1] += -2 * part**3 + 3 * part**2
    for k, weight in ((i, part**3 - 2 * part**2 + part), (i + 1, part**3 - part**2)):
        if 0 < k < len(times) - 1:  # it stands still at the start and at the end
            speed = weight * length / (times[k + 1] - times[k - 1])
            shares[k + 1] += speed
            shares[k - 1] -= speed
    return shares


def _cut(action, first: int, last: int) -> None:
    """Leaves only these frames and moves them to the start."""
    for curve in action.fcurves:
        values = [curve.evaluate(frame) for frame in range(first, last + 1)]
        curve.keyframe_points.clear()
        for i, value in enumerate(values):
            curve.keyframe_points.insert(i + 1, value).interpolation = "LINEAR"


def make_moves(armature, body, is_leader: bool) -> list:
    downloaded = {action.name[:-len("_Wolf_Rig")]: action for action in bpy.data.actions}
    kept = []
    for name, (new_name, frames) in KEPT.items():
        action = downloaded[name]
        action.name = new_name
        if frames:
            _cut(action, *frames)
        kept.append(action)
    armature.animation_data_create()
    mover = Mover(armature, body, {action.name: action for action in kept} | {"lie": downloaded["07_Lie"]})
    new = [mover.make("leap", LEAP), mover.make("hurt", HURT), mover.make("die", DIE, lies_down=True)]
    if is_leader:
        new += [mover.make("rear", REAR), mover.make("yield", YIELD, lies_down=True)]
    for action in list(bpy.data.actions):
        if action not in kept and action not in new:
            bpy.data.actions.remove(action)
    return kept + new

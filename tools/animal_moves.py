"""How four-legged animals are moved: numbers move the body, and the legs find the ground themselves.

Used inside Blender for the boar, the sheep and the bull. An animal faces -Y and Z is up, in map tiles. Turns are in degrees:
nod = nose down, tilt = roll to its left side, turn = nose to its left.
"""
from dataclasses import dataclass, field
from math import acos, atan2, cos, pi, radians, sin

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from animal_bones import Bones
from export_model import curves_of

FPS = 30
LEGS = {  # blade or nothing, upper, lower, shin, hoof
    "left_front": ("left_blade", "left_arm", "left_forearm", "left_front_shin", "left_front_hoof"),
    "right_front": ("right_blade", "right_arm", "right_forearm", "right_front_shin", "right_front_hoof"),
    "left_back": (None, "left_thigh", "left_calf", "left_back_shin", "left_back_hoof"),
    "right_back": (None, "right_thigh", "right_calf", "right_back_shin", "right_back_hoof"),
}


def wave(part: float, shift: float = 0.0) -> float:
    """Goes from -1 to 1 and back while `part` goes from 0 to 1."""
    return sin(2 * pi * (part - shift))


def soft(part: float) -> float:
    part = min(max(part, 0.0), 1.0)
    return part * part * (3 - 2 * part)


@dataclass
class Foot:
    """Where a foot is, compared with standing. fold: how far the shin is swung back, curl: the same for the hoof."""

    forward: float = 0.0
    up: float = 0.0
    side: float = 0.0
    fold: float = 0.0
    curl: float = 0.0


@dataclass
class Pose:
    """turns: how much each bone turns compared with its parent, as (nod, tilt, turn)."""

    forward: float = 0.0
    up: float = 0.0
    side: float = 0.0
    turns: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    feet: dict[str, Foot] = field(default_factory=dict)
    lying: float = 0.0  # 1 = the legs do not stand on the ground, they follow `turns`


def add(pose: Pose, **turns) -> Pose:
    for name, extra in turns.items():
        old = pose.turns.get(name, (0, 0, 0))
        pose.turns[name] = tuple(a + b for a, b in zip(old, extra))
    return pose


def rotation(nod: float, tilt: float, turn: float) -> Matrix:
    return Euler((radians(nod), radians(tilt), radians(turn)), "YXZ").to_matrix()


def about_x(way: Vector) -> float:
    return atan2(way.z, way.y)


class Mover:
    def __init__(self, armature, bones: Bones) -> None:
        self.bones = bones  # parents come before their children
        self.armature = armature
        self.rest = {bone.name: bone.matrix_local.to_3x3() for bone in armature.data.bones}
        for bone in armature.pose.bones:
            bone.rotation_mode = "QUATERNION"
        self.misses = 0.0  # tiles; the farthest that any foot was from where it had to be

    def _solve(self, pose: Pose) -> dict[str, Matrix]:
        """How every bone is turned compared with the standing animal."""
        turned: dict[str, Matrix] = {}
        places: dict[str, Vector] = {}

        def put(name: str, turn: Matrix) -> None:
            parent, start, _ = self.bones[name]
            if parent:
                places[name] = places[parent] + turned[parent] @ (start - self.bones[parent][1])
            else:
                places[name] = start + Vector((pose.side, -pose.forward, pose.up))
            turned[name] = turn

        for name in self.bones:
            parent = self.bones[name][0]
            put(name, (turned[parent] if parent else Matrix.Identity(3)) @ rotation(*pose.turns.get(name, (0, 0, 0))))
        for leg, (_, upper, lower, shin, hoof) in LEGS.items():
            if pose.lying >= 1:
                continue
            free = {name: turned[name] for name in (upper, lower, shin, hoof)}
            foot = pose.feet.get(leg, Foot())
            # The shin and the hoof are given. The two bones above them bend so that they meet the shin.
            shin_turn = rotation(foot.fold, 0, 0)
            hoof_turn = rotation(foot.fold + foot.curl, 0, 0)
            sole = self.bones[hoof][2] + Vector((foot.side, -foot.forward, foot.up))
            fetlock = sole - hoof_turn @ (self.bones[hoof][2] - self.bones[hoof][1])
            joint = fetlock - shin_turn @ (self.bones[shin][2] - self.bones[shin][1])
            top = places[upper]
            first = self.bones[upper][2] - self.bones[upper][1]
            second = self.bones[lower][2] - self.bones[lower][1]
            way = joint - top
            flat = Vector((0, way.y, way.z))
            a, b = Vector((0, first.y, first.z)).length, Vector((0, second.y, second.z)).length
            reach = min(max(flat.length, abs(a - b) + 0.005), (a + b) * 0.998)
            if pose.lying <= 0:
                self.misses = max(self.misses, abs(flat.length - reach))
            corner = acos(min(max((a * a + reach * reach - b * b) / (2 * a * reach), -1), 1))
            # Elbows point back, and so does the bend of a front leg; the knee of a back leg points forward.
            angle = about_x(flat) + (corner if "front" in leg else -corner)
            knee = Vector((0, cos(angle), sin(angle))) * a
            rest_knee = flat.normalized() * reach - knee
            lean = atan2(way.x, -way.z)  # a leg that stands wider than its shoulder
            aside = Matrix.Rotation(-lean, 3, "Y")
            put(upper, aside @ Matrix.Rotation(about_x(knee) - about_x(first), 3, "X"))
            put(lower, aside @ Matrix.Rotation(about_x(rest_knee) - about_x(second), 3, "X"))
            put(shin, shin_turn)
            put(hoof, hoof_turn)
            if pose.lying > 0:
                for name, other in free.items():
                    turned[name] = turned[name].to_quaternion().slerp(other.to_quaternion(), pose.lying).to_matrix()
        return turned

    def _put_on_ground(self, body, frames: int) -> None:
        """Lift or lower every frame, so the body touches the ground. The tip of an ear may sink into it."""
        root = self.armature.pose.bones["hips"]
        for frame in range(1, frames + 2):
            bpy.context.scene.frame_set(frame)
            view = bpy.context.evaluated_depsgraph_get()
            heights = sorted(vertex.co.z for vertex in body.evaluated_get(view).data.vertices)
            root.location += self.rest["hips"].inverted() @ Vector((0, 0, -heights[len(heights) // 300]))
            root.keyframe_insert("location", frame=frame)

    def make(self, name: str, seconds: float, pose_at, falling=None):
        """pose_at(part) gives the pose, where part goes from 0 to 1. falling: a body that has to lie on the ground."""
        action = bpy.data.actions.new(name)
        self.armature.animation_data_create().action = action
        frames = round(seconds * FPS)
        last: dict[str, Quaternion] = {}
        self.misses = 0.0
        for frame in range(frames + 1):
            pose = pose_at(frame / frames)
            turned = self._solve(pose)
            for bone_name in self.bones:
                parent, bone = self.bones[bone_name][0], self.armature.pose.bones[bone_name]
                rest = self.rest[bone_name]
                before = turned[parent] if parent else Matrix.Identity(3)
                turn = (rest.inverted() @ before.inverted() @ turned[bone_name] @ rest).to_quaternion()
                if bone_name in last and last[bone_name].dot(turn) < 0:
                    turn.negate()
                last[bone_name] = turn
                bone.rotation_quaternion = turn
                bone.keyframe_insert("rotation_quaternion", frame=frame + 1)
            root = self.armature.pose.bones["hips"]
            root.location = self.rest["hips"].inverted() @ Vector((pose.side, -pose.forward, pose.up))
            root.keyframe_insert("location", frame=frame + 1)
        if falling:
            self._put_on_ground(falling, frames)
        for curve in curves_of(action):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
        self.armature.animation_data.action = None
        print(f"{name}: {frames} frames, feet miss by {self.misses * 100:.1f} cm")
        return action


def step(part: float, stands: float, length: float, height: float, fold: float, curl: float) -> Foot:
    """One foot of a walk or a run. It is on the ground for the first `stands` of the time."""
    part %= 1.0
    if part < stands:
        done = part / stands
        # Near the end the heel lifts, and the shin leans over the hoof.
        off = soft((done - 0.65) / 0.35)
        return Foot(forward=length * (0.5 - done), fold=-14 + 28 * done + 8 * off, curl=14 - 28 * done + 14 * off,
                    up=0.012 * off)
    done = (part - stands) / (1 - stands)
    lifted = sin(pi * done) ** 0.8
    start, end = 22, -14
    return Foot(forward=length * (-0.5 + soft(done)), up=height * sin(pi * min(done * 1.1, 1)) + 0.012 * (1 - soft(done * 3)),
                fold=start + (end - start) * soft(done) + fold * lifted,
                curl=(1 - soft(done)) * 0 + 14 * soft((done - 0.6) / 0.4) + curl * lifted)

"""All movements of the boar. The body is moved by hand-written numbers, and the legs find the ground themselves.

Used by convert_boar.py inside Blender. The boar faces -Y and Z is up, in map tiles. Turns are in degrees:
nod = nose down, tilt = roll to its left side, turn = nose to its left.
"""
from dataclasses import dataclass, field
from math import acos, atan2, cos, degrees, pi, radians, sin

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from boar_body import BONES

FPS = 30
LEGS = {  # blade or nothing, upper, lower, shin, hoof
    "left_front": ("left_blade", "left_arm", "left_forearm", "left_front_shin", "left_front_hoof"),
    "right_front": ("right_blade", "right_arm", "right_forearm", "right_front_shin", "right_front_hoof"),
    "left_back": (None, "left_thigh", "left_calf", "left_back_shin", "left_back_hoof"),
    "right_back": (None, "right_thigh", "right_calf", "right_back_shin", "right_back_hoof"),
}
ORDER = tuple(BONES)  # parents come before their children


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


def rotation(nod: float, tilt: float, turn: float) -> Matrix:
    return Euler((radians(nod), radians(tilt), radians(turn)), "YXZ").to_matrix()


def about_x(way: Vector) -> float:
    return atan2(way.z, way.y)


class Mover:
    def __init__(self, armature) -> None:
        self.armature = armature
        self.rest = {bone.name: bone.matrix_local.to_3x3() for bone in armature.data.bones}
        for bone in armature.pose.bones:
            bone.rotation_mode = "QUATERNION"
        self.misses = 0.0  # tiles; the farthest that any foot was from where it had to be

    def _solve(self, pose: Pose) -> dict[str, Matrix]:
        """How every bone is turned compared with the standing boar."""
        turned: dict[str, Matrix] = {}
        places: dict[str, Vector] = {}

        def put(name: str, turn: Matrix) -> None:
            parent, start, _ = BONES[name]
            if parent:
                places[name] = places[parent] + turned[parent] @ (start - BONES[parent][1])
            else:
                places[name] = start + Vector((pose.side, -pose.forward, pose.up))
            turned[name] = turn

        for name in ORDER:
            parent = BONES[name][0]
            put(name, (turned[parent] if parent else Matrix.Identity(3)) @ rotation(*pose.turns.get(name, (0, 0, 0))))
        for leg, (_, upper, lower, shin, hoof) in LEGS.items():
            if pose.lying >= 1:
                continue
            free = {name: turned[name] for name in (upper, lower, shin, hoof)}
            foot = pose.feet.get(leg, Foot())
            # The shin and the hoof are given. The two bones above them bend so that they meet the shin.
            shin_turn = rotation(foot.fold, 0, 0)
            hoof_turn = rotation(foot.fold + foot.curl, 0, 0)
            sole = BONES[hoof][2] + Vector((foot.side, -foot.forward, foot.up))
            fetlock = sole - hoof_turn @ (BONES[hoof][2] - BONES[hoof][1])
            joint = fetlock - shin_turn @ (BONES[shin][2] - BONES[shin][1])
            top = places[upper]
            first = BONES[upper][2] - BONES[upper][1]
            second = BONES[lower][2] - BONES[lower][1]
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
            for bone_name in ORDER:
                parent, bone = BONES[bone_name][0], self.armature.pose.bones[bone_name]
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
        for curve in action.fcurves:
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


WALK_TIME, WALK_STANDS, WALK_LENGTH = 1.0, 0.64, 0.40
RUN_TIME, RUN_STANDS, RUN_LENGTH = 14 / 30, 0.30, 0.56


def ears(back: float, flick: float = 0.0) -> dict:
    return {"left_ear": (0, 0, back + flick), "right_ear": (0, 0, -back)}


def walk(part: float) -> Pose:
    feet = {leg: step(part + shift, WALK_STANDS, WALK_LENGTH, 0.07, 26, 24) for leg, shift in
            {"left_back": 0, "left_front": 0.75, "right_back": 0.5, "right_front": 0.25}.items()}
    bob = wave(2 * part, 0.1)
    return Pose(up=-0.022 + 0.007 * bob, side=0.012 * wave(part), feet=feet, turns={
        "hips": (0.8 * bob, 2.0 * wave(part), 2.5 * wave(part, 0.2)), "spine": (0, -1.5 * wave(part), -2.5 * wave(part, 0.2)),
        "chest": (0, -1.5 * wave(part, 0.25), -1.5 * wave(part, 0.2)), "neck": (7 + 2 * wave(2 * part, 0.3), 0, 1.5 * wave(part)),
        "head": (4 + 2 * wave(2 * part, 0.4), 0, 0), "tail": (0, 0, 14 * wave(part)), "tail_end": (0, 0, 14 * wave(part, 0.15)),
        "left_blade": (7 * wave(part, 0.35), 0, 0), "right_blade": (7 * wave(part, 0.85), 0, 0), **ears(3, 0),
    })


def gallop(part: float, head: float = 0.0) -> Pose:
    """head: how low the head is held, 1 = ready to hit with the tusks."""
    feet = {
        "left_back": step(part, RUN_STANDS, RUN_LENGTH, 0.13, 42, 40),
        "right_back": step(part - 0.10, RUN_STANDS, RUN_LENGTH, 0.13, 42, 40),
        "left_front": step(part - 0.46, RUN_STANDS, RUN_LENGTH, 0.13, 62, 40),
        "right_front": step(part - 0.58, RUN_STANDS, RUN_LENGTH, 0.13, 62, 40),
    }
    # The back bends when the back legs reach forward, and stretches when they push.
    gather, rock = wave(part, 0.70), wave(part, 0.62)
    return Pose(up=-0.035 + 0.028 * wave(part, 0.18), forward=0.02 * rock, feet=feet, turns={
        "hips": (-5 * rock + 4 * gather, 0, 0), "spine": (-6 * gather + 2 * rock, 0, 0), "chest": (-4 * gather + 2 * rock, 0, 0),
        "neck": (5 + 6 * rock + 11 * head, 0, 0), "head": (3 + 4 * wave(part, 0.72) + 5 * head, 0, 0),
        "tail": (48 + 10 * rock, 0, 0), "tail_end": (16 + 14 * wave(part, 0.75), 0, 0),
        "left_blade": (13 * wave(part, 0.36), 0, 0), "right_blade": (13 * wave(part, 0.48), 0, 0), **ears(22),
    })


def idle(part: float) -> Pose:
    breath = wave(3 * part)
    look = soft((part - 0.30) / 0.10) - soft((part - 0.62) / 0.12)
    flick = max(0, wave(12 * part)) * (0.10 < part < 0.27) + max(0, wave(12 * part)) * (0.70 < part < 0.80)
    return Pose(up=-0.006 + 0.004 * breath, turns={
        "chest": (0.6 * breath, 0, 0), "neck": (6 - 1.2 * breath - 6 * look, 0, 14 * look), "head": (5 - 4 * look, 0, 12 * look),
        "tail": (0, 0, 16 * wave(4 * part)), "tail_end": (0, 0, 18 * wave(4 * part, 0.1)), **ears(0, 24 * flick),
    })


def low(depth: float) -> Pose:
    """The snout goes down to the ground while the front of the body sinks."""
    return Pose(up=-0.02 * depth, turns={
        "hips": (4 * depth, 0, 0), "spine": (4 * depth, 0, 0), "chest": (5 * depth, 0, 0),
        "neck": (24 * depth, 0, 0), "head": (15 * depth, 0, 0),
    })


def add(pose: Pose, **turns) -> Pose:
    for name, extra in turns.items():
        old = pose.turns.get(name, (0, 0, 0))
        pose.turns[name] = tuple(a + b for a, b in zip(old, extra))
    return pose


def root_up(part: float) -> Pose:
    """Digs with the snout: pushes forward and lifts, then to the other side. The first and last frames are the same."""
    push = wave(3 * part)
    pose = low(1)
    pose.forward = 0.015 * push
    return add(pose, neck=(3.5 * push, 0, 8 * wave(part)), head=(-6 * wave(3 * part, 0.15), 4 * wave(part), 7 * wave(part, 0.1)),
               tail=(0, 0, 18 * wave(3 * part)), tail_end=(0, 0, 18 * wave(3 * part, 0.1)), left_ear=(0, 0, 10 * max(0, push)),
               right_ear=(0, 0, -10 * max(0, wave(2 * part))))


def scrape(part: float) -> Pose:
    """Angry: the head is low and one front leg throws the ground back, twice."""
    at = (part * 2) % 1.0
    if at < 0.40:  # forward through the air
        done = at / 0.40
        foot = Foot(forward=-0.15 + 0.30 * soft(done), up=0.10 * sin(pi * done), fold=40 * sin(pi * done) - 10 * done + 14 * (1 - done),
                    curl=30 * sin(pi * done))
    else:  # back along the ground
        done = (at - 0.40) / 0.60
        foot = Foot(forward=0.15 - 0.30 * soft(done), up=0.008, fold=-10 + 24 * soft(done), curl=10 * soft(done))
    pull = wave(2 * part, 0.45)
    pose = low(0.55)
    pose.forward, pose.side, pose.feet = -0.035 + 0.02 * pull, 0.02, {"right_front": foot}
    return add(pose, neck=(-4 + 3 * pull, 0, 0), head=(4 * wave(2 * part, 0.6), 0, 5 * wave(part)), chest=(0, 3, 0),
               left_ear=(0, 0, 18), right_ear=(0, 0, -18), tail=(30, 0, 10 * wave(2 * part)))


def gore(part: float) -> Pose:
    """The head dips and is thrown up and to the side: this is how tusks cut."""
    dip = soft(part / 0.22) - soft((part - 0.26) / 0.16)
    toss = soft((part - 0.26) / 0.16) - soft((part - 0.52) / 0.48)
    pose = low(0.75 * dip)
    pose.forward = 0.03 * dip + 0.05 * toss
    pose.up -= 0.01 * toss
    return add(pose, hips=(-1.5 * toss, 0, 0), chest=(-3 * toss, 0, 0), neck=(-20 * toss, 0, 14 * toss), head=(-20 * toss, -16 * toss, 14 * toss),
               left_ear=(0, 0, 18), right_ear=(0, 0, -18), tail=(30 * toss, 0, 0))


def dizzy(part: float) -> Pose:
    """Stands on wide legs, sways and shakes its head."""
    sway = wave(part)
    shake = wave(5 * part) * (0.35 + 0.65 * max(0, wave(part, 0.2)))
    pose = low(0.40)
    pose.up -= 0.03
    pose.side = 0.04 * sway
    pose.feet = {leg: Foot(side=0.05 if "left" in leg else -0.05, forward=0.03 if "front" in leg else -0.03) for leg in LEGS}
    return add(pose, hips=(0, 3 * sway, 0), chest=(0, 3 * wave(part, 0.1), 0), neck=(2 * wave(2 * part), 0, 6 * wave(part, 0.15)),
               head=(0, 9 * wave(part, 0.2) + 5 * shake, 11 * shake), left_ear=(0, 0, 14 + 20 * shake), right_ear=(0, 0, -14 + 20 * shake))


def hurt(part: float) -> Pose:
    jerk = soft(part / 0.20) - soft((part - 0.25) / 0.75)
    pose = Pose(forward=-0.06 * jerk, up=-0.03 * jerk)
    return add(pose, neck=(-12 * jerk, 0, -10 * jerk), head=(-8 * jerk, 8 * jerk, -8 * jerk), left_ear=(0, 0, 25 * jerk),
               right_ear=(0, 0, -25 * jerk), chest=(3 * jerk, 0, -4 * jerk), tail=(25 * jerk, 0, 0))


def die(part: float) -> Pose:
    """The front knees give way, then it rolls onto its side and stays there."""
    kneel = soft(part / 0.32)
    roll = soft((part - 0.24) / 0.40) ** 1.25
    rest = soft((part - 0.62) / 0.38)
    legs = soft((part - 0.22) / 0.26)
    pose = Pose(up=-0.10 * kneel * (1 - roll) - 0.505 * roll, side=-0.16 * roll, lying=legs, forward=0.05 * kneel)
    pose.turns = {
        "hips": (7 * kneel * (1 - roll), 86 * roll, 0), "spine": (3 * kneel * (1 - roll), 0, 0), "chest": (4 * kneel * (1 - roll), 0, 0),
        "neck": (5 * kneel * (1 - rest) + 6 * rest, 6 * rest, -5 * roll), "head": (2 * kneel * (1 - rest), 8 * rest, -5 * roll),
        "tail": (0, 0, 10 * roll), "left_ear": (0, 0, 20 * kneel), "right_ear": (0, 0, -20 * kneel),
        "left_arm": (14, -4, 0), "right_arm": (-6, 7, 0), "left_forearm": (18 - 8 * rest, 0, 0), "right_forearm": (30 - 14 * rest, 0, 0),
        "left_front_shin": (22 - 6 * rest, 0, 0), "right_front_shin": (30 - 8 * rest, 0, 0),
        "left_thigh": (-10, -4, 0), "right_thigh": (10, 7, 0), "left_calf": (8, 0, 0), "right_calf": (-8, 0, 0),
        "left_back_shin": (12, 0, 0), "right_back_shin": (16, 0, 0),
    }
    return pose


# --- The leader of the herd: heavy, slow and proud ---

def heavy_walk(part: float) -> Pose:
    """The low head swings from side to side, and the shoulders roll over every step."""
    pose = walk(part)
    pose.up -= 0.008
    pose.side *= 1.5
    return add(pose, neck=(5, 0, 4 * wave(part)), head=(4, 3 * wave(part, 0.1), 3 * wave(part, 0.1)), chest=(0, -2.5 * wave(part, 0.25), 0),
               hips=(0, 1.5 * wave(part), 0), left_blade=(4 * wave(part, 0.35), 0, 0), right_blade=(4 * wave(part, 0.85), 0, 0))


def threaten(part: float) -> Pose:
    """Stands and stares from under its forehead. Deep breaths lift the whole chest."""
    breath = wave(2 * part)
    shift = wave(part)  # the weight goes from one side to the other
    flick = max(0, wave(12 * part)) * (0.55 < part < 0.70)
    return Pose(up=-0.012 + 0.007 * breath, side=0.012 * shift, turns={
        "hips": (0, 1.2 * shift, 0), "chest": (-1.4 * breath, 0.8 * shift, 0), "neck": (13 + 1.6 * breath, 0, 5 * wave(part, 0.1)),
        "head": (1 + 1.5 * breath, 0, 6 * wave(part, 0.15)), "tail": (0, 0, 12 * wave(3 * part)), "tail_end": (0, 0, 14 * wave(3 * part, 0.1)),
        **ears(10, 24 * flick),
    })


def call(part: float) -> Pose:
    """Stands up on its back legs, squeals for help and drops with both front hooves."""
    crouch = soft(part / 0.16) - soft((part - 0.18) / 0.12)
    rise = soft((part - 0.20) / 0.18) - soft((part - 0.58) / 0.10) ** 1.6
    land = soft((part - 0.66) / 0.05) - soft((part - 0.73) / 0.27)
    shake = wave(9 * part) * rise
    pose = Pose(up=-0.045 * crouch - 0.05 * land - 0.02 * rise, forward=-0.03 * crouch + 0.03 * land)
    for leg, late in (("left_front", 0.0), ("right_front", 0.4)):
        paw = wave(2.5 * part, 0.1 * late) * rise
        pose.feet[leg] = Foot(forward=0.10 * rise + 0.03 * paw, up=(0.60 + 0.04 * paw) * rise, fold=62 * rise + 10 * paw, curl=34 * rise)
    return add(pose, hips=(4 * crouch - 25 * rise + 3 * land, 0, 0), spine=(3 * crouch - 5 * rise, 0, 0), chest=(4 * crouch - 3 * rise + 4 * land, 0, 0),
               neck=(12 * crouch - 6 * rise + 16 * land, 0, 4 * shake), head=(8 * crouch - 14 * rise + 8 * land, 0, 7 * shake),
               left_ear=(0, 0, 22), right_ear=(0, 0, -22), tail=(40 * rise, 0, 0))


def heavy_die(part: float) -> Pose:
    """It does not give up at once: staggers, tries to stand, and only then falls."""
    if part >= 0.40:
        return die((part - 0.40) / 0.60)
    done = part / 0.40
    sway, fade = sin(2 * pi * done), sin(pi * done)
    pose = Pose(up=-0.05 * fade, side=0.05 * sway)
    return add(pose, hips=(3 * fade, 4 * sway, 0), chest=(3 * fade, 2 * sway, 0), neck=(16 * fade, 0, 8 * sway), head=(10 * fade, 8 * sway, 0),
               left_ear=(0, 0, 20 * done * fade), right_ear=(0, 0, -20 * done * fade))


def make_moves(armature, body, is_leader: bool = False) -> list:
    mover = Mover(armature)
    print(f"Feet do not slide at {WALK_LENGTH / WALK_STANDS / WALK_TIME:.2f} and {RUN_LENGTH / RUN_STANDS / RUN_TIME:.2f} tiles per second")
    own = [mover.make("call", 1.9, call)] if is_leader else []
    return [
        *own,
        mover.make("idle", 4.0, threaten if is_leader else idle),
        mover.make("root", 3.0, root_up),
        mover.make("walk", WALK_TIME, heavy_walk if is_leader else walk),
        mover.make("run", RUN_TIME, gallop),
        mover.make("charge", RUN_TIME, lambda part: gallop(part, head=1.0)),
        mover.make("scrape", 1.2, scrape),
        mover.make("gore", 0.7, gore),
        mover.make("dizzy", 2.0, dizzy),
        mover.make("hurt", 0.4, hurt),
        mover.make("die", 2.4, heavy_die, falling=body) if is_leader else mover.make("die", 1.4, die, falling=body),
    ]

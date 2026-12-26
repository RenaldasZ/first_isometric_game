"""What the hero and the heroine can do: stand, run, pull out vegetables, take the pitchfork,
rake hay and fight.

Used by convert_hero.py and convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi

from hero_poses import Poser, update
from mathutils import Matrix, Vector

UPRIGHT = (0, 1, 0.02)
STAFF_HAND = (-0.42, 1.06, 0.25)
LEFT_HANGS, RIGHT_HANGS = (0.33, 0.83, 0.07), (-0.33, 0.83, 0.07)

# Standing with empty hands. Other poses change only what they need.
REST = {
    "hips": (0, 0, 0), "yaw": 0, "lean": 0, "twist": 0, "nod": 0, "left_foot": (0, 0, 0),
    "right_foot": (0, 0, 0), "left_heel": 0, "right_heel": 0, "left": LEFT_HANGS, "right": (-0.33, 0.865, 0.07),
}

# Raking ends as it starts, so several strokes in a row look like one movement.
RAKE_STANCE = {
    "yaw": 22, "twist": 0, "left_foot": (0.05, 0, -0.20), "right_foot": (0, 0, 0.24),
    "left_heel": 18, "right_heel": 0,
}
LIFTED = dict(RAKE_STANCE, hips=(0, -0.05, 0.02), lean=16, nod=22,
              right=(-0.04, 0.92, 0.46), left=(0.12, 1.10, 0.20))
REACH_OUT = dict(RAKE_STANCE, hips=(0, -0.10, 0.15), lean=40, nod=34, twist=14,
                 right=(-0.04, 0.79, 0.65), left=(0.10, 1.07, 0.36))
PULLED = dict(RAKE_STANCE, hips=(0, -0.07, -0.05), lean=20, nod=30,
              right=(-0.05, 0.89, 0.36), left=(0.13, 1.14, 0.15))

# A quick stab: step forward and push the pitchfork with the whole body.
GUARD = {
    "hips": (0, -0.06, 0), "yaw": -38, "lean": 4, "twist": 0, "nod": 4,
    "left_foot": (0, 0, 0.20), "right_foot": (-0.04, 0, -0.24), "left_heel": 0, "right_heel": 14,
    "right": (-0.22, 1.00, 0.00), "left": (-0.10, 1.07, 0.42),
}
STAB_READY = dict(GUARD, hips=(0, -0.08, -0.09), lean=0, right=(-0.25, 1.02, -0.14), left=(-0.12, 1.09, 0.28))
STAB_HIT = dict(
    GUARD, hips=(0, -0.14, 0.16), yaw=-22, lean=14, left_foot=(0, 0, 0.42), right_heel=34,
    right=(-0.16, 1.06, 0.30), left=(-0.07, 1.10, 0.69),
)

# Taking the pitchfork from the wall.
TOUCH = dict(REST, hips=(0, -0.03, 0.08), yaw=12, twist=10, lean=16, right_foot=(0, 0, 0.20), left_heel=12,
             left_foot=(0, 0, -0.04), right=(-0.13, 1.00, 0.59))


# Pulling a vegetable out of the ground with both hands: squat down, pull, stand up and throw it into the basket.
SQUAT = dict(REST, hips=(0, -0.50, 0.13), lean=90, nod=44, left_foot=(0.04, 0, 0.40), right_foot=(-0.04, 0, 0.12),
             left_heel=4, right_heel=36, right=(-0.045, 0.30, 0.64), left=(0.045, 0.30, 0.62), closed=0.2)
GRAB = dict(SQUAT, closed=1)
PULL = dict(GRAB, hips=(0, -0.44, 0.08), lean=80, right=(-0.045, 0.41, 0.58), left=(0.045, 0.41, 0.56))
LIFT = dict(SQUAT, hips=(0, -0.06, 0.22), lean=6, nod=16, left_heel=0, right_heel=16,
            right=(-0.05, 1.02, 0.56), left=(0.05, 0.98, 0.56), closed=1)
THROW = dict(LIFT, hips=(0, -0.03, 0.27), lean=-2, nod=4, right_heel=24, right=(-0.09, 1.28, 0.66),
             left=(0.09, 1.26, 0.66), closed=0)


def breathe(poser: Poser, name: str, hold) -> object:
    """Standing still. hold() puts the hands where they belong."""
    action = poser.start_action(name)
    for frame, lean in ((1, 0), (30, 2), (60, 0)):
        poser.pose(lean=lean, nod=lean / 2)
        hold()
        poser.save(frame)
    return action


def learn_to_stand(poser: Poser, walk_start: int, feet_closer: float) -> None:
    """Lowered arms and half closed hands: all other poses start from here."""
    poser.scene.frame_set(walk_start)
    fingers = {
        b.name: b.matrix_basis.to_quaternion() for b in poser.bones
        if "Hand" in b.name and not b.name.endswith("Hand")
    }
    poser.start_action("standing")
    for b in poser.bones:
        b.rotation_mode = "QUATERNION"
        b.matrix_basis = Matrix.Identity(4)
    for name, rotation in fingers.items():
        poser.bones[name].rotation_quaternion = rotation
    update()
    poser.remember_standing()
    if feet_closer:
        poser.put_foot("Left", (-feet_closer, 0, 0))
        poser.put_foot("Right", (feet_closer, 0, 0))
        poser.remember_standing()
    poser.remember_fists()
    poser.stand()
    poser.put_hand("Left", LEFT_HANGS, elbow=(0.3, 0, -1))
    poser.put_hand("Right", RIGHT_HANGS, elbow=(-0.3, 0, -1))
    poser.remember_standing()


def make_moves(poser: Poser, walk_start: int, feet_closer: float = 0.0) -> dict[str, object]:
    """walk_start: the first frame of the walk; its hands are reused while standing.

    feet_closer: how much each foot comes to the middle, for a body made with its legs apart.
    """
    learn_to_stand(poser, walk_start, feet_closer)

    def hold_staff():
        """The pitchfork stands on the ground beside the hero."""
        poser.put_hand("Right", STAFF_HAND, UPRIGHT, elbow=(-0.5, -0.6, -0.6))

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

    def hold_shaft(hands):
        way = Vector(hands["right"]) - Vector(hands["left"])
        poser.put_hand("Right", hands["right"], tuple(way))
        poser.put_hand("Left", hands["left"], tuple(way))

    def hold_spear(hands):
        """Both thumbs point at the prongs."""
        way = Vector(hands["left"]) - Vector(hands["right"])
        poser.put_hand("Right", hands["right"], tuple(way), elbow=(-0.7, 0.1, -0.8), thumb=1)
        poser.put_hand("Left", hands["left"], tuple(way), elbow=(0.5, -0.9, 0), thumb=1)

    def hold_one(hands):
        poser.put_hand("Right", hands["right"], UPRIGHT, (-0.5, -0.6, -0.6), hands["closed"])

    def hold_stem(hands):
        for side, out in (("Right", -1), ("Left", 1)):
            place = hands[side.lower()]
            elbow = (0.7 * out, -0.2 - place[1], -0.5)  # lower when the hands are high
            poser.put_hand(side, place, UPRIGHT, elbow, hands["closed"], thumb=1)

    # The pitchfork by the house stands in the same place for everyone, whatever their size.
    touch = dict(TOUCH, right=tuple(value / poser.share for value in TOUCH["right"]))
    return {
        "idle": breathe(poser, "idle", lambda: None),
        "idle_armed": breathe(poser, "idle_armed", hold_staff),
        "run": poser.make_run("run", swing_both),  # players are too fast for a walk
        "run_armed": poser.make_run("run_armed", swing_left),
        "rake": poser.make("rake", {1: LIFTED, 9: REACH_OUT, 21: PULLED, 29: LIFTED}, hold_shaft),
        "stab": poser.make("stab", {1: GUARD, 5: STAB_READY, 9: STAB_HIT, 12: STAB_HIT, 20: GUARD}, hold_spear),
        "take": poser.make("take", {
            1: dict(REST, closed=0), 9: dict(touch, closed=0.3), 12: dict(touch, closed=1),
            22: dict(REST, right=STAFF_HAND, closed=1),
        }, hold_one),
        "pick": poser.make("pick", {
            1: SQUAT, 3: SQUAT, 6: GRAB, 9: GRAB, 14: PULL, 23: LIFT, 26: LIFT, 30: THROW, 32: THROW,
        }, hold_stem),
    }

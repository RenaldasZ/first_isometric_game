"""How Icarus sits on the ground under a tree: one knee up, the wings spread behind him. He looks around and at the sky.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi, radians, sin

from hero_poses import X, Y, Z, Poser
from mathutils import Matrix, Vector

SECONDS, EVERY = 9, 6  # how long until it repeats, and frames between the saved poses
HIPS_DOWN, HIPS_BACK, LEANS_BACK = 0.80, -0.06, 14  # tiles, and degrees
KNEE_UP_FOOT, LYING_FOOT = Vector((0.10, 0, 0.62)), Vector((-0.10, 0.075, 0.80))
ON_KNEE, ON_THIGH = Vector((0.01, 0.075, 0.03)), Vector((-0.01, 0.10, 0.02))  # from the middle of each
LAP_TURNS = 60  # degrees: the cloth between his thighs
WINGS_UP, WINGS_OUT = 45, 26  # degrees: how far they are turned from his back


def _bump(phase: float, start: float, end: float) -> float:
    """Goes from 0 to 1 and back between two moments."""
    return sin(pi * (phase - start) / (end - start)) ** 2 if start < phase < end else 0.0


def make_sitting(poser: Poser) -> dict[str, object]:
    action = poser.start_action("sit")
    frames = SECONDS * poser.scene.render.fps // EVERY * EVERY
    for frame in range(0, frames + 1, EVERY):
        phase = frame / frames % 1
        breath = sin(2 * pi * phase * 3)
        poser.stand()
        poser.shift_hips((0, -HIPS_DOWN, HIPS_BACK))
        poser.turn("Hips", -LEANS_BACK, X)
        poser.turn("Spine1", LEANS_BACK * 0.9 + 0.8 * breath, X)
        poser.turn("Spine2", 6 + 0.6 * breath, X)
        poser.plant_foot("Left", KNEE_UP_FOOT, out=4)
        _lay_leg(poser)
        poser.turn("Lap", -LAP_TURNS, X)
        aside = 26 * _bump(phase, 0.05, 0.40) - 20 * _bump(phase, 0.38, 0.62)
        up = 26 * _bump(phase, 0.62, 0.98)
        poser.turn("Neck", 0.4 * aside, Y)
        poser.turn("Head", 0.6 * aside, Y)
        poser.turn("Neck", -0.35 * up, X)
        poser.turn("Head", -0.65 * up, X)
        thigh = (poser.place("RightUpLeg") + poser.place("RightLeg")) / 2
        poser.put_hand("Left", poser.place("LeftLeg") + ON_KNEE, elbow=(0.9, -0.5, -0.3))
        poser.put_hand("Right", thigh + ON_THIGH, elbow=(-0.9, -0.2, -0.4))
        for side, sign in (("Left", 1), ("Right", -1)):
            poser.turn(f"{side}Wing", WINGS_UP + 1.5 * breath, X)
            poser.turn(f"{side}Wing", sign * WINGS_OUT, Y)
            poser.turn(f"{side}Wing", sign * 6 * cos(2 * pi * phase) * 0.3, Z)
        poser.save(frame + 1)
    return {"sit": action}


def _lay_leg(poser: Poser) -> None:
    """The right leg lies almost straight, its heel is on the ground and the toes look up."""
    poser._bend("RightLeg", LYING_FOOT, Vector((-0.35, 1, 0)))
    foot = poser.bone("RightFoot")
    turned = Matrix.Rotation(radians(-14), 3, Y) @ Matrix.Rotation(radians(-62), 3, X) @ poser.foot_turns["Right"]
    foot.matrix = Matrix.Translation(foot.head) @ turned.to_4x4()

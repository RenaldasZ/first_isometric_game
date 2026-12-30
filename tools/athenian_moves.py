"""How the young people from Athens sit in the dark, with their arms around their knees, and how a crowd cheers.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import pi, sin

from hero_poses import X, Y, Poser, update
from mathutils import Matrix, Vector

HIPS_DOWN, HIPS_BACK, FEET = 0.85, -0.16, 0.30  # tiles
SITS, CHEERS = 10, 2.4  # seconds until each of them repeats
EVERY = 5  # frames between the saved poses


def _bump(phase: float, start: float, end: float) -> float:
    """Goes from 0 to 1 and back between two moments."""
    return sin(pi * (phase - start) / (end - start)) ** 2 if start < phase < end else 0.0


def _raise_knee(poser: Poser, side: str, foot_place: Vector, knee_way: Vector) -> None:
    """The foot stays flat on the ground near the body, and the knee points up."""
    poser.plant_foot(side, foot_place, out=4)
    foot = poser.bone(f"{side}Foot")
    ankle, turned = poser.place(f"{side}Foot"), foot.matrix.to_3x3()
    poser._bend(f"{side}Leg", ankle, knee_way)
    foot.matrix = Matrix.Translation(foot.head) @ turned.to_4x4()
    update()


def _sit(poser: Poser, phase: float) -> None:
    breath, listens, hides = sin(2 * pi * phase * 3), _bump(phase, 0.10, 0.45), _bump(phase, 0.50, 0.95)
    poser.stand()
    poser.shift_hips((0, -HIPS_DOWN, HIPS_BACK))
    poser.turn("Hips", -8, X)
    poser.turn("Spine", 14 + 5 * hides, X)
    poser.turn("Spine1", 16 + 0.8 * breath + 5 * hides, X)
    poser.turn("Spine2", 10 + 0.8 * breath + 3 * hides, X)
    for side, out in (("Left", 1), ("Right", -1)):
        _raise_knee(poser, side, Vector((0.075 * out, 0, FEET + 0.02 * out)), Vector((0.10 * out, 1, 0.5)))
    poser.turn("Lap", -70, X)
    for name, share in (("Neck", 0.4), ("Head", 0.6)):
        poser.turn(name, share * (30 * listens - 6), Y)
        poser.turn(name, share * (-16 + 26 * hides - 6 * listens), X)
    for side, out in (("Left", 1), ("Right", -1)):
        shin = poser.place(f"{side}Leg").lerp(poser.place(f"{side}Foot"), 0.36 if out > 0 else 0.46)
        poser.put_hand(side, (-0.015 * out, shin.y, shin.z + 0.085), elbow=(0.9 * out, -0.4, 0.1))


def _cheer(poser: Poser, phase: float, both: bool) -> None:
    """One fist in the air, or both hands."""
    beat = sin(2 * pi * phase * 2)
    poser.pose(
        hips=(0.02 * sin(2 * pi * phase), -0.02 - 0.015 * beat, 0), lean=-3 + 2 * beat, twist=6 * sin(2 * pi * phase), nod=-10 + 3 * beat,
        left_foot=(0.03, 0, 0.05), right_foot=(-0.03, 0, -0.05), left_out=8, right_out=10,
    )
    poser.put_hand("Right", (-0.27, 1.80 + 0.09 * beat, 0.16), elbow=(-0.9, -0.1, 0.2))
    if both:
        poser.put_hand("Left", (0.29, 1.78 - 0.08 * beat, 0.14), elbow=(0.9, -0.1, 0.2))
    else:
        poser.put_hand("Left", (0.30, 0.86, 0.10), elbow=(0.9, -0.4, -0.3))


def make_athenian_moves(poser: Poser) -> dict[str, object]:
    fps = poser.scene.render.fps

    def make(name: str, seconds: float, every: int, take_pose) -> object:
        action = poser.start_action(name)
        frames = round(seconds * fps) // every * every
        for frame in range(0, frames + 1, every):
            take_pose(frame / frames % 1)
            poser.save(frame + 1)
        return action

    return {
        "sit_scared": make("sit_scared", SITS, EVERY, lambda phase: _sit(poser, phase)),
        "cheer": make("cheer", CHEERS, 2, lambda phase: _cheer(poser, phase, both=False)),
        "cheer_both": make("cheer_both", CHEERS, 2, lambda phase: _cheer(poser, phase, both=True)),
    }

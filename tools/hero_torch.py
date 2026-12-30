"""How a player stands and runs with a torch in the right hand.

Used by hero_moves.py inside Blender. The legs and the left arm move as they do without it.
"""
from math import cos, pi

from hero_poses import Poser
from mathutils import Vector

NAMES = ("idle_torch", "run_torch")

TORCH_HAND = Vector((-0.29, 1.27, 0.37))  # before the shoulder, so that the fire does not come near the face
TORCH_WAY = (-0.10, 0.93, 0.34)  # up, and a little forward
ELBOW = (-0.55, -0.85, -0.15)
RUNNING_HAND = Vector((-0.12, -0.12, 0.37))  # from the shoulder: when the body goes up and down, the torch goes too
SWINGS, RISES = 0.025, 0.012


def make_torch_moves(poser: Poser, stand_like_recorded, run_like_recorded) -> dict[str, object]:
    """The two functions are those of hero_moves.py."""

    def hold(phase):
        poser.put_hand("Right", TORCH_HAND, TORCH_WAY, ELBOW, thumb=1)

    def carry(phase):
        swing, rise = cos(2 * pi * phase), cos(4 * pi * phase)
        place = poser.place("RightArm") + (RUNNING_HAND + Vector((0, RISES * rise, -SWINGS * swing))) * poser.share
        poser.put_hand("Right", place, TORCH_WAY, ELBOW, thumb=1)

    return {"idle_torch": stand_like_recorded(poser, "idle_torch", hold), "run_torch": run_like_recorded(poser, "run_torch", carry)}

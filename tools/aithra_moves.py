"""What only Aithra does: in a stormy night she walks along the shore with a lantern and finds a basket.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi

from hero_moves import REST, stand_like_recorded
from hero_poses import Poser
from mathutils import Vector

ACROSS = (1, 0, 0.12)  # the handle of the lantern lies across the hand
LANTERN_HAND = Vector((-0.27, 1.27, 0.42))  # raised a little, to see farther
ELBOW = (-0.7, -0.7, -0.1)

# She stops, goes down on her right knee, brings the lantern nearer and moves the blanket aside.
LOOKS = dict(REST, right=tuple(LANTERN_HAND), closed=1, nod=22, lean=5)
KNEELS = dict(
    LOOKS, hips=(0, -0.43, 0.02), lean=16, nod=30, left_foot=(0.03, 0, 0.30), right_foot=(-0.03, 0, -0.34), right_heel=70,
    right=(-0.48, 1.00, 0.24), left=(0.24, 0.55, 0.36),
)
REACHES = dict(KNEELS, lean=34, nod=38, hips=(0, -0.44, 0.07), left=(0.12, 0.42, 0.60), right=(-0.52, 0.98, 0.20))
UNCOVERS = dict(REACHES, left=(0.24, 0.42, 0.56), lean=32)
FIND_KEYS = {1: LOOKS, 40: KNEELS, 50: KNEELS, 68: REACHES, 78: REACHES, 94: UNCOVERS, 124: dict(UNCOVERS, nod=34, lean=30)}


def make_lantern_moves(poser: Poser, walk) -> dict[str, object]:
    """walk: the finished walk; with the lantern only the right arm is different."""

    def hold_lantern(place):
        poser.put_hand("Right", place, ACROSS, ELBOW, thumb=1)

    def walk_with_lantern():
        first, last = (int(frame) for frame in walk.frame_range)
        poser.armature.animation_data.action = walk
        poses = []
        for frame in range(first, last + 1):
            poser.scene.frame_set(frame)
            poses.append({b.name: b.matrix_basis.copy() for b in poser.bones})
        action = poser.start_action("walk_lantern")
        for i, pose in enumerate(poses):
            for b in poser.bones:
                b.matrix_basis = pose[b.name]
            poser.look_down(4)
            step = cos(4 * pi * i / (len(poses) - 1))  # the body goes up and down with every step
            hold_lantern(LANTERN_HAND + Vector((0, 0.012 * step, 0)))
            poser.save(first + i)
        return action

    def find(hands):
        hold_lantern(hands["right"])
        poser.put_hand("Left", hands["left"], elbow=(0.7, -0.5, -0.3))

    return {
        "walk_lantern": walk_with_lantern(),
        "idle_lantern": stand_like_recorded(poser, "idle_lantern", lambda phase: hold_lantern(LANTERN_HAND)),
        "find": poser.make("find", FIND_KEYS, find),
    }

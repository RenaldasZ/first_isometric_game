"""How Poseidon stands and walks: his trident touches the ground beside him, and the other hand is free.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi

from hero_moves import stand_like_recorded
from hero_poses import Poser
from mathutils import Vector

TRIDENT_HAND = (-0.47, 1.20, 0.17)
TRIDENT_WAY = (-0.03, 1, 0.02)  # from the hand to the prongs


def make_trident_moves(poser: Poser, walk) -> dict[str, object]:
    def rest(_phase):
        poser.put_hand("Right", TRIDENT_HAND, TRIDENT_WAY, elbow=(-0.8, -0.8, -0.3), thumb=1)

    def walk_with_trident():
        """The trident is a staff: it goes forward together with the left foot, stands on the ground, and stays behind."""
        first, last = (int(frame) for frame in walk.frame_range)
        poser.armature.animation_data.action = walk
        poses, feet = [], []
        for frame in range(first, last + 1):
            poser.scene.frame_set(frame)
            poses.append({b.name: b.matrix_basis.copy() for b in poser.bones})
            feet.append(poser.place("LeftFoot").z - poser.place("Hips").z)
        steps = max(range(len(feet)), key=lambda i: feet[i]) / (len(feet) - 1)  # when the left foot is the farthest
        action = poser.start_action("walk_poseidon")
        for i, pose in enumerate(poses):
            for b in poser.bones:
                b.matrix_basis = pose[b.name]
            swing = cos(2 * pi * (i / (len(poses) - 1) - steps))
            lifted = max(cos(2 * pi * (i / (len(poses) - 1) - steps + 0.22)), 0)  # while it goes forward
            place = Vector(TRIDENT_HAND) + Vector((0, 0.05 * lifted, 0.13 * swing + 0.05))
            poser.put_hand("Right", place, (-0.03, 1, 0.02 - 0.10 * swing), elbow=(-0.8, -0.8, -0.3), thumb=1)
            poser.save(first + i)
        return action

    return {"walk_poseidon": walk_with_trident(), "idle_poseidon": stand_like_recorded(poser, "idle_poseidon", rest)}

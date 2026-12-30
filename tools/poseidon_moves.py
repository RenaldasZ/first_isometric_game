"""How Poseidon stands: his trident rests on the ground beside him, and the other hand hangs free.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from hero_moves import stand_like_recorded
from hero_poses import Poser

TRIDENT_HAND = (-0.47, 1.20, 0.17)
TRIDENT_WAY = (-0.03, 1, 0.02)  # from the hand to the prongs


def make_trident_moves(poser: Poser) -> dict[str, object]:
    def rest(_phase):
        poser.put_hand("Right", TRIDENT_HAND, TRIDENT_WAY, elbow=(-0.8, -0.8, -0.3), thumb=1)

    return {"idle_poseidon": stand_like_recorded(poser, "idle_poseidon", rest)}

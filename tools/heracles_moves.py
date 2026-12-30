"""How Heracles stands: his club rests on the ground under his right hand, the left hand is on his hip.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from hero_moves import stand_like_recorded
from hero_poses import Poser

CLUB_HAND = (-0.43, 0.90, 0.20)
CLUB_WAY = (-0.10, -1, 0.16)  # from the hand to the thick end on the ground
ON_HIP = (0.235, 1.03, 0.10)


def make_club_moves(poser: Poser) -> dict[str, object]:
    def rest(_phase):
        poser.put_hand("Right", CLUB_HAND, CLUB_WAY, elbow=(-0.8, -0.5, -0.4), thumb=-1)
        poser.put_hand("Left", ON_HIP, elbow=(1, -0.35, 0))

    return {"idle_heracles": stand_like_recorded(poser, "idle_heracles", rest)}

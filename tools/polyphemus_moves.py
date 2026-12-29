"""How Polyphemus stands: a little bent under his own weight, with the club hanging in his right hand.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from hero_moves import stand_like_recorded
from hero_poses import Poser

CLUB_HAND = (-0.47, 0.86, 0.13)
CLUB_WAY = (-0.16, -0.62, 0.77)  # from the hand to the thick end
FREE_HAND = (0.47, 0.87, 0.12)


def make_giant_moves(poser: Poser) -> dict[str, object]:
    def rest(_phase):
        poser.put_hand("Right", CLUB_HAND, CLUB_WAY, elbow=(-1, -0.4, -0.3))
        poser.put_hand("Left", FREE_HAND, elbow=(1, -0.4, -0.3))

    return {"idle_giant": stand_like_recorded(poser, "idle_giant", rest)}

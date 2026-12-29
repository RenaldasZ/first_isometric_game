"""How Polyphemus stands with the club in his right hand, and how he rolls the stone that closes his cave.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from hero_moves import stand_like_recorded
from hero_poses import Poser

CLUB_HAND = (-0.47, 0.86, 0.13)
CLUB_WAY = (-0.16, -0.62, 0.77)  # from the hand to the thick end
FREE_HAND = (0.47, 0.87, 0.12)

# He faces the stone. It rolls from his left to his right: he pushes, and then reaches back for the next push.
STANCE = dict(left_foot=(0.17, 0, 0.10), right_foot=(-0.19, 0, -0.12), left_out=14, right_out=16)
REACHES = dict(STANCE, hips=(0.10, -0.10, 0.03), twist=16, lean=13, nod=6, left=(0.47, 1.17, 0.47), right=(0.03, 1.02, 0.52))
PUSHES = dict(STANCE, hips=(0.02, -0.15, 0.07), twist=4, lean=18, nod=10, left=(0.27, 1.13, 0.52), right=(-0.17, 1.02, 0.54))
PUSHED = dict(STANCE, hips=(-0.12, -0.11, 0.06), twist=-14, lean=16, nod=8, left=(0.03, 1.14, 0.52), right=(-0.42, 1.06, 0.45))
LETS_GO = dict(STANCE, hips=(-0.02, -0.08, 0.02), twist=2, lean=11, nod=5, left=(0.27, 1.12, 0.37), right=(-0.19, 1.00, 0.38))
ROLL_KEYS = {1: REACHES, 15: PUSHES, 31: PUSHED, 39: LETS_GO, 47: REACHES}  # see PUSH in client/scenes/homecoming.py


def make_giant_moves(poser: Poser) -> dict[str, object]:
    def rest(_phase):
        poser.put_hand("Right", CLUB_HAND, CLUB_WAY, elbow=(-1, -0.4, -0.3))
        poser.put_hand("Left", FREE_HAND, elbow=(1, -0.4, -0.3))

    def press(hands):
        """Both palms lie flat on the stone, the fingers point up."""
        for side, out in (("Left", 1), ("Right", -1)):
            poser.put_hand(
                side, hands[side.lower()], stick=(-out, 0.25, 0), elbow=(0.9 * out, -0.6, -0.2), closed=0.0, thumb=1,
                palm_way=(0, 0, 1), patient=True,
            )

    return {
        "idle_giant": stand_like_recorded(poser, "idle_giant", rest),
        "roll": poser.make("roll", ROLL_KEYS, press),
    }

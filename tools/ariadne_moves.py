"""How Ariadne gives the ball of thread: takes it from her belt, weighs it in her hand and tosses it to the player.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
The game knows these frames too: see client/scenes/thread_gift.py.
"""
from hero_poses import Poser
from mathutils import Vector

# palm, thumb: where those of the right hand look. closed: 1 = it is a fist.
STANDS = dict(
    hips=(0, 0, 0), lean=0, twist=0, nod=0, yaw=0, left_foot=(0, 0, 0), right_foot=(0, 0, 0), left_heel=0, right_heel=0, left_out=6, right_out=6,
    left=(0.29, 0.84, 0.05), right=(-0.29, 0.84, 0.05), palm=(1, 0, 0.1), thumb=(0, 0, 1), closed=0.35,
)
REACHES = dict(  # to the ball at her left hip
    STANDS, nod=20, twist=14, lean=4, right=(0.10, 1.01, 0.22), palm=(0.25, 0.15, -1), thumb=(0.35, 0.95, 0.2), closed=0.35,
)
TAKES = dict(REACHES, closed=0.65)
WEIGHS = dict(  # and looks at it
    STANDS, nod=16, twist=0, right=(-0.14, 1.14, 0.30), palm=(0.15, 0.97, -0.15), thumb=(-0.85, 0.20, 0.40), closed=0.50,
)
SWINGS = dict(  # her hand goes back, and her eyes are on the player
    WEIGHS, nod=0, twist=-10, lean=2, right=(-0.24, 0.88, -0.04), palm=(0.15, 0.55, 0.85), thumb=(-0.90, 0.10, 0.10), closed=0.50,
)
TOSSES = dict(
    WEIGHS, nod=-2, twist=8, lean=5, hips=(0, -0.01, 0.03), right=(-0.13, 1.22, 0.48), palm=(0.05, 0.90, 0.40), thumb=(-0.95, 0.10, -0.10), closed=0.10,
)
GIVE_KEYS = {
    1: STANDS, 17: REACHES, 22: TAKES, 38: WEIGHS, 46: dict(WEIGHS, right=(-0.14, 1.11, 0.30)), 52: WEIGHS,
    62: SWINGS, 71: TOSSES, 78: dict(TOSSES, right=(-0.13, 1.27, 0.45)), 98: STANDS,
}


def make_thread_toss(poser: Poser) -> dict[str, object]:
    def hold(hands):
        palm = Vector(hands["palm"]).normalized()
        thumb = Vector(hands["thumb"])
        thumb = (thumb - palm * thumb.dot(palm)).normalized()
        poser.put_hand(
            "Right", hands["right"], tuple(thumb), elbow=(-0.8, -0.8, -0.2), closed=hands["closed"], thumb=1, palm_way=tuple(palm), patient=True,
        )
        poser.put_hand("Left", hands["left"], elbow=(0.7, -0.5, -0.3))

    return {"toss": poser.make("toss", GIVE_KEYS, hold)}

"""How Amphitrite gives the ring back: she lifts it on her open hand and waits until it is taken.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
The game knows these frames too: see client/scenes/ring_gift.py.
"""
from hero_poses import Poser
from mathutils import Vector

# palm, thumb: where those of the right hand look. closed: 1 = it is a fist.
STANDS = dict(
    hips=(0, 0, 0), lean=0, twist=0, nod=0, yaw=0, left_foot=(0, 0, 0), right_foot=(0, 0, 0), left_heel=0, right_heel=0, left_out=6, right_out=6,
    left=(0.29, 0.84, 0.05), right=(-0.29, 0.84, 0.05), palm=(1, 0, 0.1), thumb=(0, 0, 1), closed=0.35,
)
LIFTS = dict(  # she looks at the ring in her hand
    STANDS, nod=18, twist=-4, left=(0.27, 0.88, 0.10), right=(-0.13, 1.17, 0.27), palm=(0.25, 0.92, -0.25), thumb=(-0.80, 0.25, 0.45), closed=0.45,
)
OFFERS = dict(
    LIFTS, hips=(0, -0.01, 0.03), nod=2, lean=4, twist=8, right=(-0.12, 1.16, 0.50), palm=(0.10, 1, 0.05), thumb=(-0.95, 0.10, 0.25), closed=0.12,
)
GIVE_KEYS = {1: STANDS, 22: LIFTS, 36: LIFTS, 54: OFFERS, 84: OFFERS, 112: STANDS}


def make_giving(poser: Poser) -> dict[str, object]:
    def hold(hands):
        palm = Vector(hands["palm"]).normalized()
        thumb = Vector(hands["thumb"])
        thumb = (thumb - palm * thumb.dot(palm)).normalized()
        poser.put_hand(
            "Right", hands["right"], tuple(thumb), elbow=(-0.8, -0.8, -0.2), closed=hands["closed"], thumb=1, palm_way=tuple(palm), patient=True,
        )
        poser.put_hand("Left", hands["left"], elbow=(0.7, -0.5, -0.3))

    return {"give_ring": poser.make("give_ring", GIVE_KEYS, hold)}

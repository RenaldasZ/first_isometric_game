"""How a player catches a small thing with both hands and puts it behind the belt.

Used by hero_moves.py inside Blender, as hero_skills.py. The hands have no weapon. The game knows these frames too:
see client/scenes/thread_gift.py.
"""
from hero_poses import Poser
from mathutils import Vector

NAMES = ("catch",)

# palm, thumb: where those of the right hand look; the left one is its mirror. closed: 1 = it is a fist.
STANDS = dict(
    hips=(0, 0, 0), lean=0, twist=0, nod=0, yaw=0, left_foot=(0, 0, 0), right_foot=(0, 0, 0), left_heel=0, right_heel=0, left_out=0, right_out=0,
    left=(0.27, 0.80, 0.04), right=(-0.27, 0.80, 0.04), palm=(1, 0, 0.1), thumb=(0, 0, 1), closed=0.35, far=0.0,
)
WAITS = dict(  # the open hands make a bowl
    STANDS, hips=(0, -0.02, 0.01), lean=5, nod=-3, left=(0.075, 1.17, 0.42), right=(-0.075, 1.17, 0.42), palm=(0.55, 0.70, -0.30), thumb=(-0.10, 0.55, 0.80), closed=0.05,
)
CATCHES = dict(WAITS, hips=(0, -0.03, 0), nod=10, left=(0.052, 1.12, 0.36), right=(-0.052, 1.12, 0.36), closed=0.40)
LOOKS = dict(CATCHES, hips=(0, 0, 0), lean=2, nod=20, left=(0.052, 1.16, 0.32), right=(-0.052, 1.16, 0.32))
# far: 1 = the left hand is by itself again, 0 = it mirrors the right one.
TUCKS = dict(
    STANDS, nod=18, twist=8, left=(0.27, 0.80, 0.06), right=(0.08, 1.12, 0.165), palm=(0.25, 0.10, -1), thumb=(0.35, 0.95, 0.2), closed=0.50, far=1.0,
)
CATCH_KEYS = {1: STANDS, 11: WAITS, 17: WAITS, 20: CATCHES, 30: LOOKS, 38: LOOKS, 52: TUCKS, 57: TUCKS, 72: dict(STANDS, far=1.0)}


def make_catching(poser: Poser) -> dict[str, object]:
    def hold(hands):
        # The nearer a hand is to hanging, the more its elbow looks back and not to the side.
        hangs = min(max((0.95 - hands["right"][1]) / 0.15, 0), 1)
        palm = Vector(hands["palm"]).normalized()
        thumb = Vector(hands["thumb"])
        thumb = (thumb - palm * thumb.dot(palm)).normalized()
        poser.put_hand(
            "Right", hands["right"], tuple(thumb), elbow=(-0.8 + 0.5 * hangs, -0.8, -0.2 - 0.5 * hangs), closed=hands["closed"], thumb=1, palm_way=tuple(palm), patient=True,
        )
        alone = max(hands["far"], hangs)
        palm = Vector((-palm.x, palm.y, palm.z)).lerp(Vector((-1, 0, 0.1)), alone).normalized()
        thumb = Vector((-thumb.x, thumb.y, thumb.z)).lerp(Vector((0, 0, 1)), alone)
        thumb = (thumb - palm * thumb.dot(palm)).normalized()
        poser.put_hand(
            "Left", hands["left"], tuple(thumb), elbow=(0.8 - 0.5 * alone, -0.8, -0.2 - 0.5 * alone), closed=hands["closed"], thumb=1, palm_way=tuple(palm), patient=True,
        )

    return {"catch": poser.make("catch", CATCH_KEYS, hold)}

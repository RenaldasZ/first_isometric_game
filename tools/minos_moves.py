"""How Minos pulls the ring off his finger, looks at it, and throws it far away.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
The game turns him toward the window meanwhile: see client/scenes/ring_throw.py, which also knows these frames.
"""
from hero_poses import Poser
from mathutils import Vector

# palm, thumb: where those of the right hand look. closed: 1 = it is a fist.
# at: 1 = the left fingers hold the ring. out: how far they have pulled it, 1 = off the finger. down: 1 = into the right palm.
STANDS = dict(
    hips=(0, 0, 0), lean=0, twist=0, nod=0, yaw=0, left_foot=(0, 0, 0), right_foot=(0, 0, 0), left_heel=0, right_heel=0, left_out=6, right_out=6,
    left=(0.29, 0.84, 0.05), right=(-0.29, 0.84, 0.05), palm=(1, 0, 0.1), thumb=(0, 0, 1), closed=0.35, at=0, out=0, down=0,
)
RAISES = dict(
    STANDS, hips=(0, -0.01, -0.01), nod=20, twist=-3, left=(0.17, 1.13, 0.27), right=(-0.07, 1.14, 0.30),
    palm=(-0.10, -0.80, -0.55), thumb=(0.35, 0.40, -0.80), closed=0.1,
)
HOLDS_RING = dict(RAISES, at=1)
PULLS = dict(HOLDS_RING, out=0.55)
IS_OFF = dict(HOLDS_RING, out=1.15, nod=22)
GIVES = dict(IS_OFF, down=1, palm=(0.30, 0.85, -0.30), thumb=(-0.80, 0.30, 0.30), right=(-0.06, 1.10, 0.29), closed=0.45)
LOOKS = dict(
    GIVES, at=0, left=(0.27, 0.93, 0.13), right=(-0.12, 1.22, 0.33), palm=(0.15, 0.80, -0.55), thumb=(-0.85, 0.35, 0.1), closed=0.65, nod=16,
)
WINDS_UP = dict(
    LOOKS, hips=(-0.03, -0.05, -0.08), lean=-7, twist=-34, yaw=-14, nod=-4, left_foot=(0.05, 0, 0.16), right_foot=(-0.05, 0, -0.10), right_out=22,
    left=(0.20, 1.12, 0.36), right=(-0.40, 1.42, -0.16), palm=(0.10, 0.35, 0.93), thumb=(0.85, 0.40, -0.20), closed=0.9,
)
THROWS = dict(
    WINDS_UP, hips=(0.02, -0.04, 0.09), lean=10, twist=22, yaw=6, nod=-6, right_heel=24, right_out=14,
    left=(0.30, 0.98, 0.02), right=(-0.12, 1.55, 0.52), palm=(0, -0.10, 1), thumb=(0.95, 0.25, 0), closed=0.35,
)
FOLLOWS = dict(
    THROWS, hips=(0.02, -0.06, 0.11), lean=16, twist=32, right_heel=32, left=(0.31, 0.90, -0.02),
    right=(0.10, 1.12, 0.50), palm=(0.20, -0.80, -0.30), thumb=(0.90, 0.10, 0.10), closed=0.25,
)
THROW_RING_KEYS = {
    1: STANDS, 18: RAISES, 25: HOLDS_RING, 33: PULLS, 41: IS_OFF, 52: GIVES, 58: GIVES, 68: LOOKS, 84: LOOKS, 97: WINDS_UP, 100: WINDS_UP,
    106: THROWS, 113: FOLLOWS, 119: FOLLOWS, 142: STANDS,
}


def make_ring_throw(poser: Poser) -> dict[str, object]:
    def pinch() -> Vector:
        return (poser.place("LeftHandIndex4") + poser.place("LeftHandThumb4")) / 2

    def ring_place(out: float, down: float) -> Vector:
        first, last = poser.place("RightHandRing1"), poser.place("RightHandRing4")
        on_finger = first.lerp(poser.place("RightHandRing2"), 0.55)
        return on_finger.lerp(last, out).lerp(poser.place("RightGrip"), down)

    def hold(hands):
        def reach(side, place, thumb, palm, closed, elbow):
            palm = Vector(palm).normalized()
            thumb = Vector(thumb)
            poser.put_hand(
                side, tuple(place), tuple((thumb - palm * thumb.dot(palm)).normalized()), elbow=elbow, closed=closed, thumb=1,
                palm_way=tuple(palm), patient=True,
            )

        reach("Right", hands["right"], hands["thumb"], hands["palm"], hands["closed"], (-1, -0.6, -0.2))
        at = hands["at"]
        # The left hand comes from the side: the back of it looks up, and the thumb is under the finger.
        palm, thumb = Vector((-1, 0, 0.1)).lerp(Vector((-0.45, -0.55, -0.55)), at), Vector((0, 0, 1)).lerp(Vector((-0.55, 0.15, -0.65)), at)
        place = Vector(hands["left"])
        reach("Left", place, thumb, palm, 0.35 + 0.35 * at, (1, -0.6, -0.2))
        if at > 0:
            goal = place
            for _ in range(5):
                goal = goal + ring_place(hands["out"], hands["down"]) - pinch()
                reach("Left", place.lerp(goal, at), thumb, palm, 0.35 + 0.35 * at, (1, -0.6, -0.2))

    return {"throw_ring": poser.make("throw_ring", THROW_RING_KEYS, hold)}

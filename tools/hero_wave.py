"""How a player calls the wave of Poseidon: scoops with the open left hand, raises it, and throws the water out.

Used by hero_moves.py inside Blender, as hero_skills.py. The weapon stays where it is while the player stands. Whoever
has two swords makes the same movement with both of them.
"""
from collections.abc import Callable

from hero_poses import Poser
from hero_skills import PALM_DOWN, PALM_IN, mirrored_way, smooth_way
from mathutils import Vector

NAMES = ("call", "call_axe", "call_swords")

STANDS = {
    "hips": (0, 0, 0), "yaw": 0, "lean": 0, "twist": 0, "nod": 0, "left_foot": (0, 0, 0), "right_foot": (0, 0, 0),
    "left_heel": 0, "right_heel": 0, "left_out": 0, "right_out": 0, "wide": 0.0,
}
SCOOPS = dict(STANDS, hips=(0, -0.15, 0.03), lean=20, nod=12, twist=-8, left_foot=(0.03, 0, 0.16), wide=1.0)
RAISES = dict(STANDS, hips=(0, -0.01, 0.02), lean=-9, nod=-14, twist=4, left_foot=(0.03, 0, 0.16), wide=2.0)
THROWS = dict(STANDS, hips=(0, -0.13, 0.12), lean=15, nod=2, twist=-4, left_foot=(0.03, 0, 0.16), right_heel=16, wide=3.0)
# "wide" says how far along its way the hand is. The water breaks at frame 21, see WAVE in shared/skills.py.
KEYS = {1: STANDS, 8: SCOOPS, 16: RAISES, 18: dict(RAISES, lean=-11), 23: THROWS, 28: THROWS, 38: dict(STANDS, wide=4.0)}

# Of the open hand, from its shoulder: its place (outward, up, forward), and where the thumb and the palm look.
HANGS = (Vector((0.10, -0.60, 0.04)), Vector((0, 0, 1)), Vector((-1, 0, 0)))
OPEN_HAND = (
    HANGS,
    (Vector((-0.04, -0.46, 0.34)), Vector((1, 0.1, 0.1)), Vector((-0.1, 1, 0.1))),
    (Vector((0.12, 0.52, 0.12)), Vector((-0.7, 0.1, -0.5)), Vector((-0.1, 0.35, 1))),
    (Vector((0.36, 0.02, 0.40)), Vector((-0.5, 0.8, 0)), Vector((0.2, -0.2, 1))),
    HANGS,
)
# Of a hand with a sword: its place, and where the blade looks. The first and the last are SWORD_HANGS in hero_moves.py.
SWORD_WAY = (
    (Vector((0.08, -0.55, 0.05)), Vector((0.08, -0.62, 0.78))),
    (Vector((0.00, -0.46, 0.28)), Vector((-0.10, -0.40, 0.90))),
    (Vector((0.20, 0.42, 0.10)), Vector((0.20, 0.95, 0.10))),
    (Vector((0.46, -0.04, 0.22)), Vector((0.85, 0.12, 0.50))),
    (Vector((0.08, -0.55, 0.05)), Vector((0.08, -0.62, 0.78))),
)


def make_calls(poser: Poser, hold_staff: Callable[[], None], shoulder_axe: Callable[[], None]) -> dict[str, object]:
    def with_open_hand(hold_weapon: Callable[[], None]):
        def hold(hands):
            hold_weapon()
            wide = hands["wide"]
            place, thumb = smooth_way([(place, thumb) for place, thumb, _ in OPEN_HAND], wide)
            i = min(int(wide), len(OPEN_HAND) - 2)
            palm = OPEN_HAND[i][2].lerp(OPEN_HAND[i + 1][2], wide - i)
            place = poser.place("LeftArm") + place * poser.share
            poser.put_hand("Left", place, tuple(thumb), Vector((0.8, -0.6, -0.2)), closed=0, thumb=1, palm_way=palm, patient=True)

        return hold

    def with_swords(hands):
        wide = hands["wide"]
        place, way = smooth_way(SWORD_WAY, wide)
        palm = PALM_IN.lerp(PALM_DOWN, max(1 - abs(wide - 3), 0))
        for side in ("Left", "Right"):
            hand = poser.place(f"{side}Arm") + mirrored_way(place, side) * poser.share
            elbow = mirrored_way(Vector((0.5, -0.6, -0.6)), side)
            poser.put_hand(side, hand, tuple(mirrored_way(way, side)), elbow, thumb=1, palm_way=mirrored_way(palm, side), patient=True)

    return {
        "call": poser.make("call", KEYS, with_open_hand(hold_staff)),
        "call_axe": poser.make("call_axe", KEYS, with_open_hand(shoulder_axe)),
        "call_swords": poser.make("call_swords", KEYS, with_swords),
    }

"""The strong blows that Heracles teaches: two for each weapon. See shared/skills.py for when each of them hits.

Used by hero_moves.py inside Blender. See hero_poses.py for what the numbers mean. All of these movements are played
at their own speed, 24 frames a second, so frame 12 is seen 11 / 24 seconds after the start.
"""
from math import cos, radians, sin

from hero_poses import Poser
from mathutils import Vector

# --- Both hands on a long shaft that moves around the body ---
# heading = where the weapon points: 0 = forward, 90 = to the left, -90 = to the right; rise = degrees above level.
# The middle between the hands is seen from the middle between the shoulders: out = how far it is, at = in which
# direction (the same angle as heading), down = how much lower. apart = tiles between the hands.
SWEEP_GUARD = {
    "hips": (0, -0.08, 0), "yaw": -30, "lean": 5, "twist": -4, "nod": 4,
    "left_foot": (0.03, 0, 0.22), "right_foot": (-0.06, 0, -0.24), "left_heel": 0, "right_heel": 12,
    "left_out": 0, "right_out": 36,
    "heading": -8, "rise": 6, "out": 0.32, "at": -10, "down": 0.34, "apart": 0.40,
}
SWEEP_READY = dict(
    SWEEP_GUARD, hips=(-0.03, -0.12, -0.09), yaw=-52, lean=3, twist=-42, nod=2, right_heel=0,
    heading=-118, rise=8, out=0.34, at=-72, down=0.22, apart=0.36,
)
SWEEP_PAST = dict(
    SWEEP_GUARD, hips=(0.04, -0.17, 0.10), yaw=22, lean=14, twist=44, nod=8, right_heel=36, right_out=14,
    left_foot=(0.05, 0, 0.34), heading=112, rise=-4, out=0.36, at=62, down=0.30, apart=0.36,
)
SWEEP_KEYS = {1: SWEEP_GUARD, 9: SWEEP_READY, 11: SWEEP_READY, 20: SWEEP_PAST, 23: SWEEP_PAST, 34: SWEEP_GUARD}

AXE_SWING_GUARD = dict(SWEEP_GUARD, yaw=-16, heading=-14, rise=32, out=0.36, at=-14, down=0.26, apart=0.12)
AXE_SWING_READY = dict(
    AXE_SWING_GUARD, hips=(-0.04, -0.12, -0.10), yaw=-48, lean=0, twist=-46, nod=0, right_heel=0,
    heading=-142, rise=22, out=0.38, at=-82, down=0.10, apart=0.24,
)
AXE_SWING_PAST = dict(
    AXE_SWING_GUARD, hips=(0.05, -0.20, 0.12), yaw=26, lean=16, twist=46, nod=8, right_heel=40, right_out=12,
    left_foot=(0.06, 0, 0.38), heading=118, rise=2, out=0.44, at=64, down=0.24, apart=0.12,
)
AXE_SWING_KEYS = {
    1: AXE_SWING_GUARD, 11: AXE_SWING_READY, 13: dict(AXE_SWING_READY, heading=-148, twist=-49), 23: AXE_SWING_PAST,
    27: dict(AXE_SWING_PAST, heading=124, twist=48), 41: AXE_SWING_GUARD,
}

# --- A deep thrust with a trident: a long step, and the whole body behind the prongs ---
THRUST_READY = dict(
    hips=(0, -0.17, -0.17), yaw=-56, lean=-3, twist=-6, nod=0, left_foot=(0, 0.05, 0.16), right_foot=(-0.05, 0, -0.28),
    left_heel=0, right_heel=0, left_out=0, right_out=48, right=(-0.24, 1.02, -0.34), left=(-0.10, 1.06, 0.10),
)
THRUST_HIT = dict(
    THRUST_READY, hips=(0, -0.27, 0.27), yaw=-14, lean=24, nod=-4, twist=2, left_foot=(0.02, 0, 0.66), right_heel=46,
    right_out=30, right=(-0.12, 1.02, 0.48), left=(-0.05, 1.05, 0.84),
)

# --- An axe that splits the ground: far back over the head, a step, and down with the weight of the whole body ---
SPLIT_READY = dict(
    hips=(0, -0.02, -0.10), yaw=-8, lean=-17, twist=-4, nod=-8, left_foot=(0.02, 0.10, 0.12), right_foot=(-0.06, 0, -0.18),
    left_heel=0, right_heel=0, left_out=0, right_out=30, arm=-6, far=0.50, side=-0.05, tilt=-108, aim=-0.08, apart=0.22,
)
SPLIT_DOWN = dict(
    SPLIT_READY, hips=(0, -0.38, 0.22), yaw=4, lean=52, twist=6, nod=2, left_foot=(0.05, 0, 0.52), right_heel=48,
    arm=132, far=0.50, side=-0.02, tilt=116, aim=0.0, apart=0.12,
)

# --- Two swords ---
# wide = where both hands go, from 0 (guard) through 1 (raised to the sides) and 2 (crossed in front) to 3 (thrown apart).
SCISSORS = {
    "hips": (0, -0.07, 0), "yaw": -4, "lean": 6, "twist": 0, "nod": 6,
    "left_foot": (0.03, 0, 0.27), "right_foot": (-0.05, 0, -0.17), "left_heel": 0, "right_heel": 10,
    "left_out": 0, "right_out": 28, "wide": 0.0,
}
SCISSORS_OPEN = dict(SCISSORS, hips=(0, -0.05, -0.05), lean=-7, nod=-4, right_heel=0, wide=1.0)
SCISSORS_SHUT = dict(SCISSORS, hips=(0, -0.17, 0.13), lean=17, nod=8, left_foot=(0.03, 0, 0.36), right_heel=28, wide=2.0)
SCISSORS_THROWN = dict(SCISSORS_SHUT, hips=(0, -0.13, 0.16), lean=4, nod=-2, right_heel=32, wide=3.0)
SCISSORS_KEYS = {
    1: SCISSORS, 6: SCISSORS_OPEN, 12: SCISSORS_SHUT, 14: SCISSORS_SHUT, 20: SCISSORS_THROWN, 22: SCISSORS_THROWN,
    32: dict(SCISSORS, wide=4.0),
}
# Of the right hand from its shoulder, and of its blade: to the right, up, forward. The left one is the mirror image,
# but when they cross, it is lower.
SCISSORS_WAY = (
    (Vector((0.07, -0.27, 0.22)), Vector((-0.05, 0.50, 0.85))),
    (Vector((0.40, -0.02, 0.08)), Vector((0.95, 0.22, -0.10))),
    (Vector((-0.27, -0.16, 0.38)), Vector((-0.62, 0.05, 0.78))),
    (Vector((0.44, -0.06, 0.10)), Vector((0.97, 0.10, 0.10))),
    (Vector((0.07, -0.27, 0.22)), Vector((-0.05, 0.50, 0.85))),
)
LEFT_LOWER = 0.13  # tiles, while they cross

# The whirl: the game turns the whole body around the left foot, here it only holds the arms out. out: 0 = guard, 1 = out.
WHIRL = dict(SCISSORS)
del WHIRL["wide"]
WHIRL_GUARD = dict(WHIRL, out=0.0)
WHIRL_WIND = dict(WHIRL, hips=(0.02, -0.12, 0), twist=-26, lean=5, right_heel=20, out=0.75)
WHIRL_FAST = dict(
    WHIRL, hips=(0.05, -0.10, 0.10), twist=8, lean=7, nod=4, left_foot=(0.0, 0, 0.17), left_heel=16,
    right_foot=(-0.10, 0.09, -0.10), right_heel=34, out=1.0,
)
WHIRL_LAND = dict(WHIRL, hips=(0, -0.17, 0.02), twist=16, lean=12, right_foot=(-0.12, 0, -0.20), right_heel=16, out=0.95)
WHIRL_KEYS = {1: WHIRL_GUARD, 6: WHIRL_WIND, 9: WHIRL_FAST, 18: WHIRL_FAST, 22: WHIRL_LAND, 24: WHIRL_LAND, 34: WHIRL_GUARD}
ARM_OUT, BLADE_OUT = Vector((0.50, -0.10, 0.10)), Vector((1.0, 0.02, 0.0))
WHIRL_ELBOW = Vector((0.1, -0.6, -0.8))

PALM_IN, PALM_DOWN = Vector((-1, 0, 0)), Vector((0, -1, 0))


NAMES = ("thrust", "sweep", "axe_swing", "axe_split", "scissors", "whirl")


def mirrored_way(way: Vector, side: str) -> Vector:
    """The numbers above are for the right side of the body, which is -x."""
    return Vector((way.x if side == "Left" else -way.x, way.y, way.z))


def smooth_way(points, where: float) -> tuple[Vector, Vector]:
    """A smooth curve through all the points: the place of a hand, and where the blade looks."""
    i = min(int(where), len(points) - 2)
    part = where - i
    before, start, end, after = (points[min(max(i + j, 0), len(points) - 1)] for j in (-1, 0, 1, 2))
    place, way = (
        0.5 * (2 * b + (c - a) * part + (2 * a - 5 * b + 4 * c - d) * part ** 2 + (3 * b - a - 3 * c + d) * part ** 3)
        for a, b, c, d in zip(before, start, end, after)
    )
    return place, way.normalized()


def _level(heading: float, rise: float) -> Vector:
    heading, rise = radians(heading), radians(rise)
    return Vector((sin(heading) * cos(rise), sin(rise), cos(heading) * cos(rise)))


def make_skills(poser: Poser, spear_guard: dict, hold_spear, axe_guard: dict, hold_axe) -> dict[str, object]:
    def shoulders() -> Vector:
        return (poser.place("LeftArm") + poser.place("RightArm")) / 2

    def swing_around(right_is_front: bool):
        def hold(hands):
            middle = shoulders() + poser.share * (
                _level(hands["at"], 0) * hands["out"] - Vector((0, hands["down"], 0))
            )
            way = _level(hands["heading"], hands["rise"])
            aside = way * hands["apart"] * poser.share / 2 * (1 if right_is_front else -1)
            poser.put_hand("Right", middle + aside, tuple(way), elbow=(-0.7, -0.6, -0.4), thumb=1, patient=True)
            poser.put_hand("Left", middle - aside, tuple(way), elbow=(0.7, -0.6, -0.2), thumb=1, patient=True)

        return hold

    def hold_two(side: str, place: Vector, way: Vector, palm: Vector, elbow: Vector) -> None:
        place = poser.place(f"{side}Arm") + mirrored_way(place, side) * poser.share
        poser.put_hand(
            side, place, tuple(mirrored_way(way, side)), mirrored_way(elbow, side), thumb=1, palm_way=mirrored_way(palm, side),
            patient=True,
        )

    def cross(hands):
        wide = hands["wide"]
        place, way = smooth_way(SCISSORS_WAY, wide)
        crossed = max(1 - abs(wide - 2), 0)
        calm = max(1 - wide, wide - 3, 0)  # in the guard the palms look at each other, in the cuts at the ground
        palm = PALM_DOWN.lerp(PALM_IN, calm)
        for side, lower in (("Right", 0), ("Left", LEFT_LOWER * crossed)):
            hold_two(side, place - Vector((0, lower, 0)), way, palm, Vector((0.6, -0.7, -0.4)))

    def spread(hands):
        out = hands["out"]
        place, way = SCISSORS_WAY[0]
        for side in ("Left", "Right"):
            hold_two(
                side, place.lerp(ARM_OUT, out), way.lerp(BLADE_OUT, out).normalized(), PALM_IN.lerp(PALM_DOWN, out).normalized(),
                Vector((0.5, -0.7, -0.4)).lerp(WHIRL_ELBOW, out),
            )

    thrust = {1: spear_guard, 7: THRUST_READY, 8: THRUST_READY, 13: THRUST_HIT, 17: THRUST_HIT, 29: spear_guard}
    split = {
        1: axe_guard, 12: SPLIT_READY, 15: dict(SPLIT_READY, tilt=-114, lean=-19), 23: SPLIT_DOWN, 30: SPLIT_DOWN, 46: axe_guard,
    }
    return {
        "thrust": poser.make("thrust", thrust, hold_spear),
        "sweep": poser.make("sweep", SWEEP_KEYS, swing_around(right_is_front=False)),
        "axe_swing": poser.make("axe_swing", AXE_SWING_KEYS, swing_around(right_is_front=True)),
        "axe_split": poser.make("axe_split", split, hold_axe),
        "scissors": poser.make("scissors", SCISSORS_KEYS, cross),
        "whirl": poser.make("whirl", WHIRL_KEYS, spread),
    }

"""What the hero and the heroine can do: stand, run, pull out vegetables, take the pitchfork,
rake hay, blow into the seashell, lift a heavy stone, stab, chop with an axe,
cut with two swords and fall. The strong blows are in hero_skills.py, the call of the wave in hero_wave.py,
the leap over a bull in hero_leap.py,
and catching in hero_catch.py.

Used by convert_hero.py and convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from collections.abc import Callable
from math import cos, pi, radians, sin, tan
from pathlib import Path
from typing import NamedTuple

import hero_work
from hero_death import die
from follow_recording import Follower
from hero_poses import Poser, update
from hero_catch import make_catching
from hero_leap import make_leaps
from hero_skills import make_skills
from hero_torch import make_torch_moves
from hero_wave import make_calls
from mathutils import Matrix, Vector
from recordings import Recording

RECORDED = Path(__file__).parent / "recorded"
# Pieces of the recordings that repeat well, found with follow_recording.find_loop: start, length and seam in frames.
RUN_PIECE = (27, 88, 24)
STAND_PIECE = (102, 816, 48)
RUN_FRAMES = 32  # of the animation; the game plays it faster, so there are enough of them for quick legs
LOOKS_AROUND = 0.45  # the person looked straight to the side, which is too much for someone who just waits
STAND_EVERY = 4  # frames between the saved poses of someone who hardly moves
ARMS_OUT = 5  # degrees; our heroes have wider bodies than the people in the recordings

UPRIGHT = (0, 1, 0.02)
STAFF_HAND = (-0.42, 1.06, 0.25)
LEFT_HANGS, RIGHT_HANGS = (0.33, 0.83, 0.07), (-0.33, 0.83, 0.07)

# Standing with empty hands. Other poses change only what they need.
REST = {
    "hips": (0, 0, 0), "yaw": 0, "lean": 0, "twist": 0, "nod": 0, "left_foot": (0, 0, 0),
    "right_foot": (0, 0, 0), "left_heel": 0, "right_heel": 0, "left": LEFT_HANGS, "right": (-0.33, 0.865, 0.07),
}

# Taking a weapon from the ground. The hands go down at both sides, for a sword or for a shaft.
# The game measures where they are at GRAB_AT, and puts the weapon exactly there (client/world/character.py).
GRAB_AT = 26  # frame
GRAB_DOWN = dict(
    REST, hips=(0, -0.60, -0.14), lean=46, pitch=38, nod=4, left_foot=(0.02, 0, 0.24), right_foot=(-0.02, 0, -0.20), right_heel=52,
    left_out=10, right_out=10, left=(0.27, 0.06, 0.38), right=(-0.27, 0.06, 0.38), closed=0, grips=1,
)
GRAB_KEYS = {
    1: dict(REST, left_out=0, right_out=0, pitch=0, closed=0, grips=0),
    22: GRAB_DOWN, GRAB_AT: dict(GRAB_DOWN, closed=1), 29: dict(GRAB_DOWN, closed=1),
    42: dict(GRAB_DOWN, hips=(0, -0.24, -0.06), lean=22, pitch=14, nod=8, right_heel=30, left=(0.33, 0.47, 0.30), right=(-0.33, 0.47, 0.30), closed=1),
    58: dict(REST, left_out=0, right_out=0, pitch=0, closed=1, grips=1),
}

# Carried by the water. The game lays the whole body down; here only the loose arms and legs move.
SWEPT = dict(
    REST, left_out=8, right_out=8, nod=-14, lean=-8, twist=6, left=(0.60, 1.62, 0.02), right=(-0.56, 1.30, 0.16),
    left_foot=(0.10, 0.10, 0.16), right_foot=(-0.08, 0.22, -0.10), left_heel=30, right_heel=40,
)
SWEPT_KEYS = {
    1: SWEPT,
    16: dict(SWEPT, lean=10, nod=6, twist=-8, left=(0.52, 1.30, 0.26), right=(-0.60, 1.60, 0.04), left_foot=(0.08, 0.26, -0.06), right_foot=(-0.10, 0.08, 0.10)),
    31: dict(SWEPT, lean=2, nod=-8, twist=-4, left=(0.60, 1.40, -0.06), right=(-0.48, 1.76, 0.10), left_foot=(0.10, 0.16, 0.20), right_foot=(-0.08, 0.12, -0.12)),
    46: dict(SWEPT, lean=14, nod=8, twist=8, left=(0.50, 1.72, 0.12), right=(-0.60, 1.36, 0.08), left_foot=(0.08, 0.08, -0.10), right_foot=(-0.10, 0.26, 0.14)),
    61: SWEPT,
}

GUARD = {
    "hips": (0, -0.06, 0), "yaw": -38, "lean": 4, "twist": 0, "nod": 4,
    "left_foot": (0, 0, 0.20), "right_foot": (-0.04, 0, -0.24), "left_heel": 0, "right_heel": 14,
    "left_out": 0, "right_out": 38,  # the hips are turned to the right, and the back leg with them
    "right": (-0.22, 1.00, 0.00), "left": (-0.10, 1.07, 0.42),
}
# A stab. The right foot stays where it was while standing, and the left one makes a real step: up, forward and down.
# While one stab follows another, both feet stay in their places, and only at the end the left one steps back.
STAB_FOOT = (0, 0, 0.42)
STAB_GUARD = dict(
    GUARD, hips=(0, -0.06, 0.17), left_foot=STAB_FOOT, right_foot=(0, 0, -0.07), right=(-0.22, 1.00, 0.17), left=(-0.10, 1.07, 0.59),
)
STAB_READY = dict(STAB_GUARD, hips=(0, -0.08, 0.08), lean=0, right=(-0.25, 1.02, 0.03), left=(-0.12, 1.09, 0.45))
STAB_HIT = dict(
    STAB_GUARD, hips=(0, -0.14, 0.33), yaw=-22, lean=14, right_heel=34, right=(-0.16, 1.06, 0.47), left=(-0.07, 1.10, 0.86),
)
FEET_TOGETHER = dict(
    STAB_GUARD, hips=(0, -0.03, 0.02), left_foot=(0, 0, 0), right_foot=(0, 0, 0), right_heel=0, right_out=12,
    right=(-0.22, 1.00, 0.02), left=(-0.10, 1.07, 0.44),
)
AFTER_STAB = {
    9: STAB_HIT, 12: STAB_HIT, 20: STAB_GUARD,
    33: STAB_GUARD, 37: dict(STAB_GUARD, hips=(0, -0.05, 0.08), left_foot=(0, 0.08, 0.20)), 41: FEET_TOGETHER,
}
STAB_KEYS = {1: FEET_TOGETHER, 5: dict(STAB_READY, left_foot=(0, 0.09, 0.22)), **AFTER_STAB}
STAB_AGAIN_KEYS = {1: STAB_GUARD, 5: STAB_READY, **AFTER_STAB}

# A heavy blow with a long axe, as when somebody splits wood: up over the head, then down to the front.
# The middle between the hands goes around the shoulders: arm is its direction, 0 = up, 90 = forward, 180 = down;
# far = how far it is, side = to the left. tilt is the same kind of angle for the axe, aim = how much its head
# points to the left. apart = tiles between the hands: on the way down the right one slides to the left one.
# There is no key in the middle of the blow, because a movement slows down at every key.
AXE_GUARD = {
    "hips": (0, -0.05, 0), "yaw": -16, "lean": 3, "twist": -4, "nod": 4,
    "left_foot": (0.02, 0, 0.16), "right_foot": (-0.05, 0, -0.18), "left_heel": 0, "right_heel": 8,
    "left_out": 0, "right_out": 30,
    "arm": 112, "far": 0.42, "side": -0.17, "tilt": -58, "aim": -0.10, "apart": 0.12,
}
AXE_READY = dict(
    AXE_GUARD, hips=(0, -0.06, -0.08), yaw=-10, lean=-10, twist=-4, nod=-4, left_foot=(0.02, 0, 0.20),
    right_heel=0, arm=8, far=0.47, side=-0.07, tilt=-82, aim=-0.14, apart=0.26,
)
AXE_DOWN = dict(
    AXE_GUARD, hips=(0, -0.20, 0.20), yaw=6, lean=38, twist=10, nod=16, left_foot=(0.04, 0, 0.46), right_heel=38,
    arm=130, far=0.45, side=-0.03, tilt=112, aim=0.0, apart=0.12,
)
AXE_KEYS = {
    1: AXE_GUARD, 8: AXE_READY, 10: dict(AXE_READY, tilt=-92, lean=-13), 18: AXE_DOWN, 22: AXE_DOWN, 34: AXE_GUARD,
}

# The axe is heavy, so it is carried on the right shoulder. The hand holds its end in front of the chest.
# Both places are seen from the joint of the shoulder.
ON_SHOULDER = Vector((0.035, 0.088, -0.01))
AXE_HAND = Vector((0.02, -0.16, 0.37))

# A cut with one of two short swords, slanting from over the shoulder down to the other hip. The strength comes from
# the chest, which turns with the blow, and the arm is straight when it hits. The feet stay in their places, because
# the blows follow each other quickly. All this is for the right hand, mirrored() makes the left one.
SWORD_GUARD = {
    "hips": (0, -0.07, 0), "yaw": -4, "lean": 6, "twist": -4, "nod": 6,
    "left_foot": (0.03, 0, 0.27), "right_foot": (-0.05, 0, -0.17), "left_heel": 0, "right_heel": 10,
    "left_out": 0, "right_out": 28, "arm": 0.0,
}
SWORD_READY = dict(SWORD_GUARD, hips=(0, -0.07, -0.05), yaw=-14, lean=0, twist=-30, nod=4, arm=1.0)
SWORD_CUT = dict(SWORD_GUARD, hips=(0, -0.14, 0.12), yaw=14, lean=15, twist=34, nod=10, right_heel=26, arm=3.0)
SWORD_BACK = dict(SWORD_GUARD, arm=4.0)
CUT_KEYS = {1: SWORD_GUARD, 6: SWORD_READY, 7: SWORD_READY, 15: SWORD_CUT, 17: SWORD_CUT, 27: SWORD_BACK, 32: SWORD_BACK}
# The way of the hand, seen from its shoulder, and of the blade: outward, up, forward. "arm" above says how far along
# this way the hand is: 0 = guard, 1 = raised, 2 = hits, 3 = beside the other hip, 4 = guard again.
SWORD_WAY = (
    (Vector((0.07, -0.27, 0.22)), Vector((-0.05, 0.50, 0.85))),
    (Vector((0.22, 0.24, -0.10)), Vector((0.10, 0.60, -0.80))),
    (Vector((-0.04, -0.08, 0.52)), Vector((0.02, 0.18, 1.00))),
    (Vector((-0.36, -0.36, 0.18)), Vector((-0.80, -0.45, 0.25))),
    (Vector((0.07, -0.27, 0.22)), Vector((-0.05, 0.50, 0.85))),
)

# With empty work for both hands the swords hang beside the legs and look forward and down.
SWORD_HANGS, HANGING_WAY = Vector((0.08, -0.55, 0.05)), Vector((0.08, -0.62, 0.78))
# Where the palms look (outward, up, forward). See also palm_in_cut.
PALM_IN = Vector((-1, 0, 0))

# The shaft of the pitchfork that leans on the house.
TOUCH = (-0.13, 1.00, 0.59)

# Blowing into the seashell: take it from the stone, blow, and put it back.
LIPS = Vector((0, 0.075, 0.135))  # from the lower end of the head bone
FROM_LIPS = Vector((0.075, -0.035, 0.175))  # to the hand that holds the shell
WITH_SHELL = dict(REST, left=(0.10, 0.98, 0.66), closed=0, at_lips=0)
del WITH_SHELL["right"]
REACH_SHELL = dict(WITH_SHELL, left=(0.10, 0.97, 0.86), hips=(0, -0.10, 0.24), lean=46, nod=26, twist=-18, left_foot=(0, 0, 0.30), right_heel=18)
HOLD_SHELL = dict(REACH_SHELL, closed=0.6)
BLOW_SHELL = dict(WITH_SHELL, lean=-7, nod=-10, hips=(0, -0.02, 0.10), left_foot=(0, 0, 0.30), right_heel=8, closed=0.6, at_lips=1)
SHELL_KEYS = {
    1: dict(WITH_SHELL, left=LEFT_HANGS), 10: REACH_SHELL, 12: HOLD_SHELL, 23: BLOW_SHELL,
    34: dict(BLOW_SHELL, lean=-11, nod=-14), 45: BLOW_SHELL, 56: HOLD_SHELL, 58: REACH_SHELL,
    68: dict(WITH_SHELL, left=LEFT_HANGS),
}

# Trying to lift the heavy stone. First the right hand leans the pitchfork on the stone: LEANING_FORK in
# client/world/character.py says how it stands there. The stone does not know how tall somebody is.
AT_FORK = (-0.50, 0.98, 0.33)
UNDER_STONE = {"left": (0.27, 0.55, 0.50), "right": (-0.27, 0.55, 0.50)}
WITH_STONE = dict(REST, right=STAFF_HAND, grips=0, left_out=0, right_out=0)
LEAN_FORK = dict(WITH_STONE, hips=(0, -0.03, 0.03), lean=8, nod=10, right=AT_FORK)
CROUCH = dict(WITH_STONE, **UNDER_STONE, hips=(0, -0.44, 0.06), lean=58, nod=34, grips=1,
              left_foot=(0.07, 0, 0.14), right_foot=(-0.07, 0, -0.12), right_heel=16, left_out=10, right_out=14)
STRAIN = dict(CROUCH, hips=(0, -0.38, 0.03), lean=58, nod=26)
STRAIN_MORE = dict(CROUCH, hips=(0, -0.35, 0.01), lean=58, nod=18, right_heel=22)
TIRED = dict(WITH_STONE, hips=(0, -0.05, -0.02), lean=20, nod=32, left=(0.30, 0.86, 0.20), right=(-0.32, 0.88, 0.20),
             left_foot=(0.04, 0, 0.08), right_foot=(-0.04, 0, -0.06))
STONE_KEYS = {
    1: WITH_STONE, 9: LEAN_FORK, 11: LEAN_FORK, 21: CROUCH, 29: STRAIN, 40: STRAIN_MORE, 45: STRAIN, 56: STRAIN_MORE,
    60: CROUCH, 69: TIRED, 75: TIRED, 81: LEAN_FORK, 82: LEAN_FORK, 88: WITH_STONE,
}

# Really lifting it: the same beginning, then the stone goes up and over, and the gift rises from the ground.
# The game moves the stone together with the hands, see client/scenes/heavy_stone.py.
UP_STONE = {"left": (0.27, 0.84, 0.52), "right": (-0.27, 0.84, 0.52)}
HIGH_STONE = {"left": (0.27, 1.20, 0.50), "right": (-0.27, 1.20, 0.50)}
OVER_STONE = {"left": (0.25, 1.50, 0.62), "right": (-0.25, 1.50, 0.62)}
LIFTING = {
    frame: dict(key, gift=0) for frame, key in STONE_KEYS.items() if frame <= 45
}
RISE = dict(LIFTING[45], **UP_STONE, hips=(0, -0.20, 0.04), lean=36, nod=16, right_heel=22)
STAND_UP = dict(LIFTING[45], **HIGH_STONE, hips=(0, -0.06, 0.08), lean=8, nod=-4, right_heel=20)
PUSH_OVER = dict(LIFTING[45], **OVER_STONE, hips=(0, -0.05, 0.16), lean=12, nod=-14, right_heel=32)
AMAZED = dict(LIFTING[1], left=(0.36, 0.90, 0.20), right=(-0.38, 0.92, 0.20), hips=(0, -0.02, -0.03), lean=-2, nod=14,
              left_foot=(0.04, 0, 0.08), right_foot=(-0.04, 0, -0.06))
GIFT_PLACE = (-0.24, 1.12, 0.56)  # where the hand takes it; the same for everyone
REACH_GIFT = dict(AMAZED, right=GIFT_PLACE, left=(0.33, 0.85, 0.12), hips=(0, -0.03, 0.05), lean=8, nod=8, right_heel=8)
TAKE_GIFT = dict(REACH_GIFT, gift=1)
RAISE_GIFT = dict(TAKE_GIFT, right=(-0.32, 1.66, 0.16), left=(0.42, 0.92, 0.10), hips=(0, 0, 0), lean=-6, nod=-20, right_heel=0)
LIFT_KEYS = LIFTING | {
    54: dict(LIFTING[40], lean=60), 72: RISE, 86: STAND_UP, 97: PUSH_OVER, 101: PUSH_OVER, 114: AMAZED, 134: AMAZED,
    146: REACH_GIFT, 150: TAKE_GIFT, 166: RAISE_GIFT, 180: RAISE_GIFT, 197: dict(LIFTING[1], gift=1),
}

# Two swords come out of the ground, one for each hand.
GIFT_PLACE_LEFT = (0.24, 1.12, 0.56)
REACH_BOTH = dict(REACH_GIFT, left=GIFT_PLACE_LEFT, lean=13, hips=(0, -0.04, 0.09))
TAKE_BOTH = dict(REACH_BOTH, gift=1)
RAISE_BOTH = dict(TAKE_BOTH, right=(-0.34, 1.62, 0.20), left=(0.34, 1.62, 0.20), hips=(0, 0, 0), lean=-6, nod=-20, right_heel=0)
HANGING_BOTH = dict(LIFTING[1], gift=1, right=(-0.31, 0.88, 0.08), left=(0.31, 0.88, 0.08))
LIFT_FOR_SWORDS_KEYS = {
    frame: dict(key, lower=0) for frame, key in (LIFT_KEYS | {
        146: REACH_BOTH, 150: TAKE_BOTH, 166: RAISE_BOTH, 180: RAISE_BOTH, 197: HANGING_BOTH,
    }).items()
}
LIFT_FOR_SWORDS_KEYS[197]["lower"] = 1


def mirrored(keys: dict[int, dict]) -> dict[int, dict]:
    """The chest turns to the other side, but the feet stay where they are."""
    return {frame: dict(key, yaw=-key["yaw"], twist=-key["twist"]) for frame, key in keys.items()}


# A feather of a crane sticks out of the ground. The left hand takes it, the eyes look at it, and it goes behind the belt.
FEATHER_IN_GROUND = (0.10, 0.20, 0.58)  # the same place for everyone, see GATHERED_AT in client/world/character.py
WITH_FEATHER = dict(WITH_SHELL, left=LEFT_HANGS)
REACH_FEATHER = dict(
    WITH_FEATHER, left=FEATHER_IN_GROUND, hips=(0, -0.52, 0.10), lean=62, nod=34, twist=-30,
    left_foot=(0.02, 0, 0.32), right_foot=(-0.02, 0, -0.16), right_heel=58,
)
SEE_FEATHER = dict(WITH_FEATHER, left=(0.12, 1.14, 0.36), lean=2, nod=16, closed=0.6, left_foot=(0, 0, 0.16), right_heel=4)
TUCK_FEATHER = dict(SEE_FEATHER, left=(0.20, 1.02, 0.17), nod=22, left_foot=(0, 0, 0.06), right_heel=0)
GATHER_KEYS = {
    1: WITH_FEATHER, 11: REACH_FEATHER, 13: dict(REACH_FEATHER, closed=0.6), 24: SEE_FEATHER, 31: SEE_FEATHER,
    40: TUCK_FEATHER, 42: dict(TUCK_FEATHER, closed=0), 50: WITH_FEATHER,
}

# A piece of wax in a hollow tree: the hand goes in, breaks it off, and the rest is the same as with a feather.
WAX_IN_TREE = (0.10, 1.20, 0.60)  # in the hollow for everyone, see HOLLOW in client/world/forest_trees.py
REACH_WAX = dict(WITH_FEATHER, left=WAX_IN_TREE, hips=(0, -0.03, 0.10), lean=14, nod=4, twist=-22, left_foot=(0, 0, 0.22), right_heel=14)
HOLD_WAX = dict(REACH_WAX, closed=0.6)
WAX_KEYS = {
    1: WITH_FEATHER, 12: REACH_WAX, 15: HOLD_WAX, 19: dict(HOLD_WAX, lean=18, twist=-27, nod=0), 24: dict(HOLD_WAX, lean=11, twist=-17),
    35: SEE_FEATHER, 42: SEE_FEATHER, 51: TUCK_FEATHER, 53: dict(TUCK_FEATHER, closed=0), 61: WITH_FEATHER,
}

# With two swords: the left hand sticks its one into the ground, takes the shell, and afterwards pulls the sword out.
# grips: 1 = the hand turns as the sword wants, tilt = how many degrees down the sword points.
SWORD_STANDS = (0.35, 0.48, 0.42)  # the hand on it; the point is a little under the ground
SWORD_IN_HAND = dict(WITH_SHELL, left=(0.32, 0.87, 0.08), closed=1, grips=1, tilt=38)
STICK_SWORD = dict(
    SWORD_IN_HAND, left=SWORD_STANDS, tilt=62, hips=(0, -0.38, 0.08), lean=60, nod=36, twist=-28, left_foot=(0, 0, 0.30), right_heel=26,
)
LEAVE_SWORD = dict(STICK_SWORD, closed=0)
SHELL_WITH_SWORDS_KEYS = {
    1: SWORD_IN_HAND, 11: STICK_SWORD, 13: STICK_SWORD, 15: LEAVE_SWORD,
    **{frame + 13: dict(SHELL_KEYS[frame], grips=0, tilt=62) for frame in (10, 12, 23, 34, 45, 56, 58)},
    80: LEAVE_SWORD, 82: STICK_SWORD, 84: STICK_SWORD, 95: SWORD_IN_HAND,
}
GATHER_WITH_SWORDS_KEYS = {
    1: SWORD_IN_HAND, 11: STICK_SWORD, 13: STICK_SWORD, 15: LEAVE_SWORD,
    **{frame + 13: dict(GATHER_KEYS[frame], grips=0, tilt=62) for frame in (11, 13, 24, 31, 40, 42)},
    66: LEAVE_SWORD, 68: STICK_SWORD, 70: STICK_SWORD, 81: SWORD_IN_HAND,
}
WAX_WITH_SWORDS_KEYS = {
    1: SWORD_IN_HAND, 11: STICK_SWORD, 13: STICK_SWORD, 15: LEAVE_SWORD,
    **{frame + 13: dict(WAX_KEYS[frame], grips=0, tilt=62) for frame in (12, 15, 19, 24, 35, 42, 51, 53)},
    77: LEAVE_SWORD, 79: STICK_SWORD, 81: STICK_SWORD, 92: SWORD_IN_HAND,
}


class SwordRun(NamedTuple):
    """How the arms swing while running with two swords. In map tiles, measured from the shoulder."""
    middle: float  # where the hands are on the average; more = more in front
    swing: float  # how far they go from there, forward and back
    reach: float  # from the shoulder to the hand; less = the elbow is more bent
    aside: float  # how far the hands are from the body
    elbow: tuple[float, float, float]  # where the elbows point: (away from the body, up, forward)
    blades_up: float  # degrees; how much the blades are raised on the average
    blades_swing: float  # and how much this changes
    blades_out: float  # degrees; less than 0 = the points come closer to each other in front


HIS_SWORD_RUN = SwordRun(
    middle=0.11, swing=0.14, reach=0.45, aside=0.12, elbow=(0.6, -0.7, -0.6),
    blades_up=34, blades_swing=9, blades_out=-12,
)
HER_SWORD_RUN = SwordRun(
    middle=0.02, swing=0.18, reach=0.44, aside=0.07, elbow=(0.25, -0.2, -1),
    blades_up=9, blades_swing=11, blades_out=2.86,
)


def with_firm_grip(poser: Poser, make) -> object:
    """Whoever rakes holds the shaft square to the palm."""
    slants, poser.shaft_slants = poser.shaft_slants, 0
    action = make(poser)
    poser.shaft_slants = slants
    return action


def along_sword_way(where: float) -> tuple[Vector, Vector]:
    """A smooth curve through all places of SWORD_WAY: where the hand is, and where the blade points."""
    i = min(int(where), len(SWORD_WAY) - 2)
    part = where - i
    before, start, end, after = (SWORD_WAY[min(max(i + j, 0), len(SWORD_WAY) - 1)] for j in (-1, 0, 1, 2))
    place, way = (
        0.5 * (2 * b + (c - a) * part + (2 * a - 5 * b + 4 * c - d) * part ** 2 + (3 * b - a - 3 * c + d) * part ** 3)
        for a, b, c, d in zip(before, start, end, after)
    )
    return place, way.normalized()


def palm_in_cut(where: float) -> Vector:
    """The edge of the blade goes first only if the palm looks square to the way of the blade."""
    cuts = min(max(where, 1.3), 2.9)
    (hand1, way1), (hand2, way2) = along_sword_way(cuts - 0.1), along_sword_way(cuts + 0.1)
    moves = hand2 + way2 * 0.4 - hand1 - way1 * 0.4
    palm = (way1 + way2).cross(moves).normalized()
    if palm.dot(PALM_IN) < 0:
        palm = -palm
    part = min(max(where / 1.3 if where < 1.3 else (4 - where) / 1.1, 0), 1)  # calm in the guard
    return PALM_IN.lerp(palm, part).normalized()


def outward(way: Vector, side: str) -> Vector:
    return Vector((way.x if side == "Left" else -way.x, way.y, way.z))


def breathe(poser: Poser, name: str, hold) -> object:
    """Standing still. hold() puts the hands where they belong."""
    action = poser.start_action(name)
    for frame, lean in ((1, 0), (30, 2), (60, 0)):
        poser.pose(lean=lean, nod=lean / 2)
        hold()
        poser.save(frame)
    return action


def run_like_recorded(poser: Poser, name: str, hold) -> object:
    """hold(phase) moves the arms that do something else; phase goes from 0 to 1 during two steps."""
    follower = Follower(poser, Recording(RECORDED / "run.bvh"), *RUN_PIECE)
    sink = follower.find_sink(RUN_FRAMES)
    action = poser.start_action(name)
    for frame in range(RUN_FRAMES + 1):
        phase = frame / RUN_FRAMES % 1
        follower.apply(follower.moment(phase), sink, ARMS_OUT)
        follower.bend_toes()
        hold(phase)
        poser.save(frame + 1)
    in_game = RUN_FRAMES / poser.scene.render.fps
    print(f"{name}: at normal speed {follower.speed:.2f} tiles/s, played by the game's clock "
          f"{follower.speed * follower.seconds / in_game:.2f} (RUN_ANIMATION_SPEED in client/world/character.py)")
    return action


def stand_like_recorded(poser: Poser, name: str, hold) -> object:
    """The weight moves from one leg to the other, but the feet stay in their places."""
    follower = Follower(poser, Recording(RECORDED / "stand.bvh"), *STAND_PIECE)
    sink = follower.find_sink(12)
    frames = round(follower.seconds * poser.scene.render.fps / STAND_EVERY) * STAND_EVERY
    follower.apply(follower.moment(0), sink, ARMS_OUT)
    feet = {side: poser.place(f"{side}Foot") * Vector((1, 0, 1)) for side in ("Left", "Right")}
    action = poser.start_action(name)
    for frame in range(0, frames + 1, STAND_EVERY):
        phase = frame / frames % 1
        follower.apply(follower.moment(phase).with_calm_head(LOOKS_AROUND), sink, ARMS_OUT)
        for side, place in feet.items():
            poser.plant_foot(side, place)
        hold(phase)
        poser.save(frame + 1)
    return action


def learn_to_stand(poser: Poser, walk_start: int, feet_closer: float) -> None:
    """Lowered arms and half closed hands: all other poses start from here."""
    poser.scene.frame_set(walk_start)
    fingers = {
        b.name: b.matrix_basis.to_quaternion() for b in poser.bones
        if "Hand" in b.name and not b.name.endswith("Hand")
    }
    poser.start_action("standing")
    for b in poser.bones:
        b.rotation_mode = "QUATERNION"
        b.matrix_basis = Matrix.Identity(4)
    for name, rotation in fingers.items():
        poser.bones[name].rotation_quaternion = rotation
    update()
    poser.remember_standing()
    if feet_closer:
        poser.put_foot("Left", (-feet_closer, 0, 0))
        poser.put_foot("Right", (feet_closer, 0, 0))
        poser.remember_standing()
    poser.remember_fists()
    poser.remember_straight()
    poser.stand()
    poser.put_hand("Left", LEFT_HANGS, elbow=(0.3, 0, -1))
    poser.put_hand("Right", RIGHT_HANGS, elbow=(-0.3, 0, -1))
    poser.remember_standing()


def make_moves(
    poser: Poser, walk_start: int, rake: Callable[[Poser], object], sword_run: SwordRun, feet_closer: float = 0.0
) -> dict[str, object]:
    """walk_start: the first frame of the walk; its hands are reused while standing.

    rake: hero_work.rake_gently or hero_work.rake_strongly.
    feet_closer: how much each foot comes to the middle, for a body made with its legs apart.
    """
    learn_to_stand(poser, walk_start, feet_closer)

    def hold_staff():
        """The pitchfork stands on the ground beside the hero."""
        poser.put_hand("Right", STAFF_HAND, UPRIGHT, elbow=(-0.5, -0.6, -0.6))

    def carry(phase):
        """The right arm carries the pitchfork and swings much less than the free one."""
        swing = cos(2 * pi * phase)
        shoulder = poser.place("RightArm")
        poser.put_hand(
            "Right", shoulder + Vector((-0.10, -0.40, 0.16 - 0.04 * swing)), (0, 0.45, 0.9), elbow=(-0.5, 0, -1)
        )

    def shoulder_axe():
        """The shaft always lies on the shoulder, however the shoulder moves."""
        joint = poser.place("RightArm")
        hand = joint + AXE_HAND * poser.share
        way = joint + ON_SHOULDER * poser.share - hand
        poser.put_hand("Right", hand, tuple(way), elbow=(-0.5, -0.9, 0), thumb=1)

    def hang_swords():
        for side in ("Left", "Right"):
            place = poser.place(f"{side}Arm") + outward(SWORD_HANGS, side) * poser.share
            poser.put_hand(side, place, tuple(outward(HANGING_WAY, side)), outward(Vector((0.2, 0, -1)), side), thumb=1, palm_way=outward(PALM_IN, side))

    def run_with_swords(phase):
        """The arms swing beside the body, each one together with the other leg. The blades are a little raised."""
        for side, peak in (("Left", 0.86), ("Right", 0.36)):  # when the hand is in front, as in the recording
            shoulder = poser.place(f"{side}Arm")
            forward = sword_run.middle + sword_run.swing * cos(2 * pi * (phase - peak))
            far = sword_run.reach - 0.16 * max(forward, 0)  # the elbow bends a little more in front
            place = Vector((sword_run.aside, -(far ** 2 - forward ** 2) ** 0.5, forward))
            place = shoulder + outward(place, side) * poser.share
            elbow, palm = outward(Vector(sword_run.elbow), side), outward(PALM_IN, side)
            up = radians(sword_run.blades_up + sword_run.blades_swing * cos(2 * pi * (phase - peak)))
            way = outward(Vector((tan(radians(sword_run.blades_out)), sin(up), cos(up))), side)
            poser.put_hand(side, place, tuple(way), elbow, thumb=1, palm_way=palm)

    def cut_with(side):
        other = "Left" if side == "Right" else "Right"

        def hold(hands):
            place, way = along_sword_way(hands["arm"])
            for hand, place, way, palm in (
                (side, place, way, palm_in_cut(hands["arm"])),
                (other, *SWORD_WAY[0], PALM_IN),
            ):
                place = poser.place(f"{hand}Arm") + outward(place, hand) * poser.share
                elbow = outward(Vector((0.5, -0.7, -0.4)), hand)
                poser.put_hand(hand, place, tuple(outward(way, hand)), elbow, thumb=1, palm_way=outward(palm, hand))

        return hold

    def lift_for_swords(hands):
        """As lift_stone, but both hands take something, and at the end lower it."""
        gift, lower = hands.pop("gift"), hands.pop("lower")
        hold_stone(hands)
        if gift > 0:
            for side in ("Left", "Right"):
                place, elbow = hands[side.lower()], outward(Vector((0.5, -0.6, -0.6)), side)
                poser.put_hand(side, place, elbow=elbow)
                wanted = Vector(UPRIGHT).lerp(outward(HANGING_WAY, side), lower)
                way = poser.thumb_way(side).lerp(wanted, gift)
                palm = poser.palm_way(side).lerp(outward(PALM_IN, side), gift)
                poser.put_hand(side, place, tuple(way), elbow, gift, thumb=1, palm_way=palm)

    def hold_spear(hands):
        """Both thumbs point at the prongs."""
        way = Vector(hands["left"]) - Vector(hands["right"])
        poser.put_hand("Right", hands["right"], tuple(way), elbow=(-0.7, 0.1, -0.8), thumb=1)
        poser.put_hand("Left", hands["left"], tuple(way), elbow=(0.5, -0.9, 0), thumb=1)

    def hold_axe(hands):
        """The right hand is nearer to the head of the axe. Both thumbs point at it."""
        arm, tilt = radians(hands["arm"]), radians(hands["tilt"])
        shoulders = (poser.place("LeftArm") + poser.place("RightArm")) / 2
        far = hands["far"] * poser.share
        middle = shoulders + Vector((hands["side"] * poser.share, far * cos(arm), far * sin(arm)))
        way = Vector((hands["aim"], cos(tilt), sin(tilt))).normalized()
        aside = way * hands["apart"] * poser.share / 2
        poser.put_hand("Right", middle + aside, tuple(way), elbow=(-0.8, -0.4, 0.1), thumb=1)
        poser.put_hand("Left", middle - aside, tuple(way), elbow=(0.8, -0.4, 0.1), thumb=1)

    def hold_shell(hands):
        """The thumb points at the lips, as when someone drinks from a bottle. The other hand has the pitchfork."""
        hold_staff()
        lips = poser.place("Head") + LIPS * poser.share
        place = Vector(hands["left"]).lerp(lips + FROM_LIPS * poser.share, hands["at_lips"])
        elbow = (0.9, -0.6, 0.1)
        poser.put_hand("Left", place, elbow=elbow)
        way = poser.thumb_way("Left").lerp((lips - place).normalized(), min(hands["closed"] / 0.6, 1))
        poser.put_hand("Left", place, tuple(way), elbow, hands["closed"], thumb=1)

    def hold_shell_and_swords(hands):
        """The left hand as in hold_shell, but for a while it also has a sword. The right one keeps its own."""
        place = poser.place("RightArm") + outward(Vector((0.10, -0.46, 0.02)), "Right") * poser.share
        elbow = outward(Vector((0.3, 0, -1)), "Right")
        way = outward(Vector((0.35, -0.35, 0.87)), "Right")
        poser.put_hand("Right", place, tuple(way), elbow, thumb=1, palm_way=outward(PALM_IN, "Right"))

        lips = poser.place("Head") + LIPS * poser.share
        place = Vector(hands["left"]).lerp(lips + FROM_LIPS * poser.share, hands["at_lips"])
        grips, elbow = hands["grips"], Vector((0.9, -0.6, 0.1)).lerp(Vector((0.4, 0, -1)), hands["grips"])
        poser.put_hand("Left", place, elbow=elbow)
        way = poser.thumb_way("Left").lerp((lips - place).normalized(), min(hands["closed"] / 0.6, 1))
        palm = poser.palm_way("Left").lerp(PALM_IN, grips)
        tilt = radians(hands["tilt"])
        way = way.normalized().lerp(Vector((0.06, -sin(tilt), cos(tilt))), grips)
        poser.put_hand("Left", place, tuple(way), elbow, hands["closed"], thumb=1, palm_way=palm)

    def hold_stone(hands):
        """The fingers go under its edge, the palms look up."""
        for side, way, thumb in (("Left", (1, 0, 0), 1), ("Right", (-1, 0, 0), 1)):
            place = Vector(hands[side.lower()])
            elbow = (0.55 if side == "Left" else -0.55, -0.3, -0.8)
            poser.put_hand(side, place, elbow=elbow)
            way = poser.thumb_way(side).lerp(Vector(way), hands["grips"])
            poser.put_hand(side, place, tuple(way), elbow, 0.35 * hands["grips"], thumb)

    def lift_stone(hands):
        """Until the gift is there, both hands belong to the stone."""
        gift = hands.pop("gift")
        hold_stone(hands)
        if gift > 0:
            poser.put_hand("Right", hands["right"], elbow=(-0.5, -0.6, -0.6))
            way = poser.thumb_way("Right").lerp(Vector(UPRIGHT), gift)
            poser.put_hand("Right", hands["right"], tuple(way), (-0.5, -0.6, -0.6), gift, thumb=1)

    def grab(hands):
        """Both thumbs look forward, as if a bag was carried in each hand."""
        for side, out in (("Left", 1), ("Right", -1)):
            place, elbow = Vector(hands[side.lower()]), (0.5 * out, -0.1, -0.8)
            poser.put_hand(side, place, elbow=elbow)
            way = poser.thumb_way(side).lerp(Vector((0, 0, 1)), hands["grips"])
            poser.put_hand(side, place, tuple(way), elbow, hands["closed"], thumb=1)

    def hang_loose(hands):
        for side, out in (("Left", 1), ("Right", -1)):
            poser.put_hand(side, hands[side.lower()], elbow=(0.7 * out, -0.4, -0.5))

    # What does not belong to the body stands in the same place for everyone, whatever their size.
    touch = tuple(value / poser.share for value in TOUCH)
    fixed = {
        FEATHER_IN_GROUND, WAX_IN_TREE, AT_FORK, GIFT_PLACE, GIFT_PLACE_LEFT, SWORD_STANDS, *UNDER_STONE.values(), *UP_STONE.values(), *HIGH_STONE.values(), *OVER_STONE.values(),
    }

    def for_this_size(keys):
        return {
            frame: {k: tuple(v / poser.share for v in value) if value in fixed else value for k, value in key.items()}
            for frame, key in keys.items()
        }

    return {
        "idle": stand_like_recorded(poser, "idle", lambda phase: None),
        "idle_armed": stand_like_recorded(poser, "idle_armed", lambda phase: hold_staff()),
        "idle_axe": stand_like_recorded(poser, "idle_axe", lambda phase: shoulder_axe()),
        "run_axe": run_like_recorded(poser, "run_axe", lambda phase: shoulder_axe()),
        "idle_swords": stand_like_recorded(poser, "idle_swords", lambda phase: hang_swords()),
        "run_swords": run_like_recorded(poser, "run_swords", run_with_swords),
        "cut_right": poser.make("cut_right", CUT_KEYS, cut_with("Right")),
        "cut_left": poser.make("cut_left", mirrored(CUT_KEYS), cut_with("Left")),
        "lift_swords": poser.make("lift_swords", for_this_size(LIFT_FOR_SWORDS_KEYS), lift_for_swords),
        "run": run_like_recorded(poser, "run", lambda phase: None),  # players are too fast for a walk
        "run_armed": run_like_recorded(poser, "run_armed", carry),
        "rake": with_firm_grip(poser, rake),
        "stab": poser.make("stab", STAB_KEYS, hold_spear),
        "stab_again": poser.make("stab_again", STAB_AGAIN_KEYS, hold_spear),
        "chop": poser.make("chop", AXE_KEYS, hold_axe),
        "take": hero_work.take(poser, touch, STAFF_HAND, LEFT_HANGS),
        "pick": hero_work.pick(poser),
        "grab": poser.make("grab", GRAB_KEYS, grab),
        "swept": poser.make("swept", SWEPT_KEYS, hang_loose),
        "blow": poser.make("blow", SHELL_KEYS, hold_shell),
        "blow_swords": poser.make("blow_swords", for_this_size(SHELL_WITH_SWORDS_KEYS), hold_shell_and_swords),
        "gather": poser.make("gather", for_this_size(GATHER_KEYS), hold_shell),
        "gather_swords": poser.make("gather_swords", for_this_size(GATHER_WITH_SWORDS_KEYS), hold_shell_and_swords),
        "wax": poser.make("wax", for_this_size(WAX_KEYS), hold_shell),
        "wax_swords": poser.make("wax_swords", for_this_size(WAX_WITH_SWORDS_KEYS), hold_shell_and_swords),
        "heave": poser.make("heave", for_this_size(STONE_KEYS), hold_stone),
        "lift": poser.make("lift", for_this_size(LIFT_KEYS), lift_stone),
        "die": die(poser),
    } | make_skills(poser, GUARD, hold_spear, AXE_GUARD, hold_axe) | make_calls(poser, hold_staff, shoulder_axe) | make_leaps(poser) | make_catching(poser) | make_torch_moves(poser, stand_like_recorded, run_like_recorded)

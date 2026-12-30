"""The movements of the bull, as numbers for tools/animal_moves.py.

Used by convert_bull.py inside Blender. Sizes are in map tiles. The bull is heavy: its back hardly bends.
"""
from math import pi, sin

from animal_moves import Foot, Mover, Pose, add, soft, step, wave
from bull_body import BONES

WALK_TIME, WALK_STANDS, WALK_LENGTH = 1.3, 0.64, 0.66
RUN_TIME, RUN_STANDS, RUN_LENGTH = 0.6, 0.30, 0.84
SCRAPE_TIME = 1.1


def ears(back: float, left: float = 0.0, right: float = 0.0) -> dict:
    """How far both are turned back, and how much each one flicks."""
    return {"left_ear": (0, 0, back + left), "right_ear": (0, 0, -back - right)}


def swish(part: float, wide: float) -> dict:
    """The tail swings like a rope: its end is late."""
    return {"tail": (0, wide * 0.5 * wave(part), 0), "tail_middle": (0, wide * wave(part, 0.12), 0), "tail_end": (0, wide * wave(part, 0.26), 0)}


def idle(part: float) -> Pose:
    """Breathes, looks to one side, flicks its ears and drives flies away with its tail."""
    breath = wave(3 * part)
    look = soft((part - 0.30) / 0.12) - soft((part - 0.66) / 0.14)
    fly = soft((part - 0.10) / 0.06) - soft((part - 0.32) / 0.10)
    pose = Pose(up=-0.012 + 0.004 * breath, side=0.012 * wave(part), turns={
        "chest": (-0.7 * breath, 0, 0), "neck": (4 + 0.8 * breath - 3 * look, 0, 9 * look), "neck_end": (3 - 2 * look, 0, 9 * look),
        "head": (2 + 0.8 * breath, 0, 8 * look), **ears(0, 22 * max(0, wave(14 * part)) * fly, 18 * max(0, wave(14 * part)) * (0.72 < part < 0.86)),
    })
    return add(pose, **{name: tuple(value * (0.12 + fly) for value in turn) for name, turn in swish(6 * part, 26).items()})


def walk(part: float) -> Pose:
    """Slow and heavy: the shoulders roll and the head nods with every front step."""
    feet = {leg: step(part + shift, WALK_STANDS, WALK_LENGTH, 0.12, 24, 26) for leg, shift in
            {"left_back": 0, "left_front": 0.75, "right_back": 0.5, "right_front": 0.25}.items()}
    bob = wave(2 * part, 0.1)
    return Pose(up=-0.040 + 0.010 * bob, side=0.022 * wave(part), feet=feet, turns={
        "hips": (0.5 * bob, 2.2 * wave(part), 2.0 * wave(part, 0.2)), "spine": (0, -1.2 * wave(part), -1.6 * wave(part, 0.2)),
        "chest": (0, -2.4 * wave(part, 0.25), -1.4 * wave(part, 0.2)), "neck": (4 + 1.8 * wave(2 * part, 0.30), 0, 1.5 * wave(part)),
        "neck_end": (3 + 1.4 * wave(2 * part, 0.36), 0, 1.0 * wave(part)), "head": (2 + 1.2 * wave(2 * part, 0.42), 1.5 * wave(part, 0.1), 0),
        "left_blade": (8 * wave(part, 0.35), 0, 0), "right_blade": (8 * wave(part, 0.85), 0, 0), **swish(part, 7), **ears(4),
    })


def run(part: float) -> Pose:
    """A heavy gallop: the back legs push nearly together, the front ones catch the weight one after the other."""
    feet = {
        "left_back": step(part, RUN_STANDS, RUN_LENGTH, 0.22, 40, 42),
        "right_back": step(part - 0.10, RUN_STANDS, RUN_LENGTH, 0.22, 40, 42),
        "left_front": step(part - 0.46, RUN_STANDS, RUN_LENGTH, 0.22, 58, 44),
        "right_front": step(part - 0.60, RUN_STANDS, RUN_LENGTH, 0.22, 58, 44),
    }
    gather, rock = wave(part, 0.70), wave(part, 0.62)
    return Pose(up=-0.070 + 0.050 * wave(part, 0.18), forward=0.03 * rock, feet=feet, turns={
        "hips": (-4.5 * rock + 3 * gather, 0, 0), "spine": (-3.5 * gather + 1.5 * rock, 0, 0), "chest": (-2.5 * gather + 1.5 * rock, 0, 0),
        "neck": (7 + 4 * rock, 0, 0), "neck_end": (6 + 3 * rock, 0, 0), "head": (5 + 3 * wave(part, 0.72), 0, 0),
        "tail": (42 + 8 * rock, 0, 0), "tail_middle": (12 + 10 * wave(part, 0.72), 0, 0), "tail_end": (-10 + 16 * wave(part, 0.84), 0, 0),
        "left_blade": (12 * wave(part, 0.36), 0, 0), "right_blade": (12 * wave(part, 0.50), 0, 0), **ears(20),
    })


def scrape(part: float) -> Pose:
    """It has chosen somebody: the head goes low, the horns look forward, and a front leg throws the sand back."""
    if part < 0.42:  # forward through the air
        done = part / 0.42
        foot = Foot(forward=-0.22 + 0.42 * soft(done), up=0.16 * sin(pi * done), fold=46 * sin(pi * done) - 10 * done + 14 * (1 - done),
                    curl=34 * sin(pi * done))
    else:  # back along the ground
        done = (part - 0.42) / 0.58
        foot = Foot(forward=0.20 - 0.42 * soft(done), up=0.008, fold=-10 + 24 * soft(done), curl=10 * soft(done))
    pull = wave(part, 0.45)
    return add(Pose(forward=-0.05 + 0.03 * pull, up=-0.05, side=0.03, feet={"right_front": foot}, turns={
        "hips": (1.5, 0, 0), "chest": (3 + 1.0 * pull, 2, 0), "neck": (13 + 2 * pull, 0, 0), "neck_end": (10 + 2 * pull, 0, 0),
        "head": (6 + 3 * wave(part, 0.6), 0, 4 * wave(part)), "right_blade": (7 * wave(part, 0.3), 0, 0), **ears(16),
    }), **swish(part, 16))


def make_moves(armature) -> list:
    mover = Mover(armature, BONES)
    print(f"Feet do not slide at {WALK_LENGTH / WALK_STANDS / WALK_TIME:.2f} and {RUN_LENGTH / RUN_STANDS / RUN_TIME:.2f} tiles per second")
    return [mover.make("idle", 6.0, idle), mover.make("walk", WALK_TIME, walk), mover.make("run", RUN_TIME, run),
            mover.make("scrape", SCRAPE_TIME, scrape)]

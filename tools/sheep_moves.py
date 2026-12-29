"""All movements of the sheep, as numbers for tools/animal_moves.py.

Used by convert_sheep.py inside Blender. Sizes are in map tiles. It is as heavy as an ox, so everything is slow.
"""
from animal_moves import Foot, Mover, Pose, add, soft, step, wave
from sheep_body import BONES

WALK_TIME, WALK_STANDS, WALK_LENGTH = 1.4, 0.64, 0.58
BLEAT_TIME = 2.4
TAIL_HANGS = -62  # the downloaded sheep holds it straight back


def between(part: float, start: float, end: float, change: float) -> float:
    """0, softly up to 1 at `start`, and softly back to 0 at `end`."""
    return soft((part - start) / change) - soft((part - end) / change)


def tail(wag: float = 0.0) -> dict:
    return {"tail": (TAIL_HANGS, 0, wag), "tail_end": (-14, 0, wag)}


def ears(left: float = 0.0, right: float = 0.0) -> dict:
    """They hang a little. left, right: how much each one flicks back."""
    return {"left_ear": (0, 14, 6 + left), "right_ear": (0, -14, -6 - right)}


def chew(part: float, times: int, amount: float = 1.0) -> dict:
    """The jaw goes down, to one side, and up again."""
    return {"jaw": ((1 + wave(times * part)) * amount, 0, 5 * wave(times * part, 0.25) * amount)}


def idle(part: float) -> Pose:
    """Stands and chews, looks to one side and flicks its ears."""
    breath = wave(3 * part)
    look, other_look = between(part, 0.14, 0.42, 0.10), between(part, 0.60, 0.80, 0.09)
    flick = max(0, wave(20 * part))
    return Pose(up=-0.012 + 0.005 * breath, side=0.012 * wave(part), turns={
        "hips": (0, 0.7 * wave(part), 0), "chest": (0.5 * breath, 0, 0),
        "neck": (3 - 0.8 * breath, 0, 10 * look - 6 * other_look), "neck_end": (2, 0, 12 * look - 8 * other_look),
        "head": (3 - 3 * look + 4 * other_look, 4 * look, 12 * look - 8 * other_look),
        **chew(part, 8, 1 - between(part, 0.14, 0.30, 0.05)), **tail(16 * wave(12 * part) * between(part, 0.46, 0.62, 0.04)),
        **ears(26 * flick * (0.15 < part < 0.25), 26 * flick * (0.65 < part < 0.75)),
    })


def graze(part: float) -> Pose:
    """The mouth is in the grass. It tears off a bite with a short jerk, three times, and moves the head to the next one."""
    bite = (part * 3) % 1.0
    jerk = between(bite, 0.10, 0.22, 0.12)
    side = wave(part)
    pose = Pose(up=-0.03, forward=0.02 + 0.01 * jerk, side=0.008 * side, turns={
        "hips": (1, 0, 0), "spine": (1, 0, 0), "chest": (5 - 0.6 * jerk, 0, 0),
        "neck": (60 - 2 * jerk, 0, 6 * side), "neck_end": (40 - 2 * jerk, 0, 5 * side),
        "head": (-27 - 7 * jerk, 3 * side, 4 * wave(part, 0.08)), **chew(part, 9),
        **tail(14 * wave(8 * part) * between(part, 0.55, 0.85, 0.05)), **ears(20 * max(0, wave(12 * part)) * (part < 0.17)),
    })
    # One front leg stands ahead of the other, as grazing animals do.
    pose.feet = {"left_front": Foot(forward=0.13, fold=-9, curl=9), "right_front": Foot(forward=-0.07, fold=5, curl=-5)}
    return pose


def bleat(part: float) -> Pose:
    """Lifts its head, opens its mouth and calls. The voice trembles, and so does the jaw."""
    time = part * BLEAT_TIME
    lifted = soft(time / 0.45) - soft((time - 1.75) / 0.65)
    opened = soft((time - 0.32) / 0.22) - soft((time - 1.35) / 0.45)
    return Pose(up=-0.012 + 0.004 * lifted, turns={
        "chest": (-1.5 * lifted, 0, 0), "neck": (3 - 7 * lifted, 0, 0), "neck_end": (2 - 5 * lifted, 0, 0),
        "head": (3 - 9 * lifted, 0, 0), "jaw": (opened * (13 + 1.2 * wave(9 * time)), 0, 0),
        **tail(8 * wave(4 * time) * opened), **ears(14 * opened, 14 * opened),
    })


def walk(part: float) -> Pose:
    feet = {leg: step(part + shift, WALK_STANDS, WALK_LENGTH, 0.10, 26, 24) for leg, shift in
            {"left_back": 0, "left_front": 0.75, "right_back": 0.5, "right_front": 0.25}.items()}
    bob, sway = wave(2 * part, 0.1), wave(part)
    pose = Pose(up=-0.042 + 0.012 * bob, side=0.018 * sway, feet=feet, turns={
        "hips": (0.7 * bob, 1.8 * sway, 2 * wave(part, 0.2)), "spine": (0, -1.2 * sway, -2 * wave(part, 0.2)),
        "chest": (0, -1.4 * wave(part, 0.25), -1.2 * wave(part, 0.2)),
        "neck": (9 + 2 * wave(2 * part, 0.3), 0, 1.5 * sway), "neck_end": (4 + 1.5 * wave(2 * part, 0.35), 0, 0),
        "head": (-5 - 2 * wave(2 * part, 0.4), 0, 0), **tail(9 * sway), **ears(5 * bob, 5 * bob),
    })
    return add(pose, left_blade=(6 * wave(part, 0.35), 0, 0), right_blade=(6 * wave(part, 0.85), 0, 0))


def make_moves(armature) -> list:
    mover = Mover(armature, BONES)
    print(f"Feet do not slide at {WALK_LENGTH / WALK_STANDS / WALK_TIME:.2f} tiles per second")
    return [mover.make("idle", 6.0, idle), mover.make("graze", 4.5, graze), mover.make("walk", WALK_TIME, walk),
            mover.make("bleat", BLEAT_TIME, bleat)]

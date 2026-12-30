"""How a player leaps over a running bull, as on the walls of Knossos, and what happens when the leap fails.

Used by hero_moves.py inside Blender. Like the fall in hero_death.py, these movements are made of angles, because most
of the time the feet are in the air. The game moves the player forward; here the body only goes up, turns over and lands.
"""
from math import radians

from hero_death import THICKNESS, _put_leg
from hero_poses import Poser, update
from mathutils import Matrix, Vector

NAMES = ("leap", "tossed")

# turned: the whole body, forward; 180 = the head is down. bend, twist: the back; nod: the head.
# thighs and shins are seen from the body: 0 = straight on, 90 = forward, -90 = back. Pairs are left, right.
# Hands are measured from the shoulders and seen from the body too: outward, up, forward.
STANDS = {
    "turned": 0, "bend": 0, "twist": 0, "nod": 0, "thighs": (1, 1), "shins": (-1, -1), "apart": (2, 2), "heels": (0, 0),
    "left": (0.12, -0.56, 0.07), "right": (0.12, -0.56, 0.07),
}

# --- The leap. client/world/leap.py and shared/bull_leap.py know the same moments ---
TAKES_OFF, HIGHEST, LANDS, LEAP_ENDS = 6, 18, 31, 47  # frames, 24 in a second
HIGHEST_HIPS = 2.46  # tiles, the same for everybody: the bull is not smaller for a smaller one
TOUCHES, LETS_GO = 14, 18  # the hands are on its back
BACK_HEIGHT, HANDS_APART = 1.66, 0.17  # tiles
LEAP = {
    1: dict(STANDS, turned=8, bend=6, twist=-10, thighs=(34, -14), shins=(6, -58), heels=(0, 40), left=(0.18, -0.42, -0.16), right=(0.12, -0.30, 0.26)),
    4: dict(STANDS, turned=12, bend=12, thighs=(30, 18), shins=(-26, -72), heels=(4, 40), left=(0.22, -0.46, -0.20), right=(0.22, -0.46, -0.20)),
    TAKES_OFF: dict(STANDS, turned=16, bend=2, nod=-8, thighs=(-2, 58), shins=(-10, -34), heels=(42, 30), left=(0.12, 0.08, 0.44), right=(0.12, 0.08, 0.44)),
    10: dict(STANDS, turned=52, bend=6, nod=-14, thighs=(-20, 20), shins=(-56, -58), heels=(50, 50), left=(0.06, 0.38, 0.32), right=(0.06, 0.38, 0.32)),
    TOUCHES: dict(STANDS, turned=118, bend=-4, nod=-18, thighs=(-14, -4), shins=(-52, -62), heels=(55, 55), left=(0.04, 0.50, 0.12), right=(0.04, 0.50, 0.12)),
    LETS_GO: dict(STANDS, turned=192, bend=-14, nod=-20, thighs=(4, -10), shins=(-30, -44), heels=(58, 58), left=(0.04, 0.50, 0.04), right=(0.04, 0.50, 0.04)),
    22: dict(STANDS, turned=254, bend=-10, nod=-12, thighs=(24, 14), shins=(-34, -42), apart=(4, 4), heels=(50, 50), left=(0.28, 0.34, 0.12), right=(0.28, 0.34, 0.12)),
    27: dict(STANDS, turned=318, bend=6, nod=6, thighs=(46, 38), shins=(-16, -22), apart=(5, 5), heels=(24, 24), left=(0.44, 0.02, 0.18), right=(0.44, 0.02, 0.18)),
    LANDS: dict(STANDS, turned=364, bend=14, nod=8, thighs=(40, 30), shins=(-14, -20), apart=(6, 6), heels=(10, 14), left=(0.40, -0.10, 0.30), right=(0.40, -0.10, 0.30)),
    35: dict(STANDS, turned=382, bend=24, nod=-8, thighs=(98, 90), shins=(-16, -20), apart=(8, 8), heels=(8, 14), left=(0.30, -0.26, 0.36), right=(0.30, -0.26, 0.36)),
    41: dict(STANDS, turned=370, bend=12, nod=-4, thighs=(44, 38), shins=(-14, -18), apart=(5, 5), left=(0.20, -0.46, 0.18), right=(0.20, -0.46, 0.18)),
    LEAP_ENDS: dict(STANDS, turned=360),
}

# --- The bull was quicker: it throws the player on the back, and they get up again ---
THROWN, BACK_LANDS, SITS, TOSSED_ENDS = 3, 12, 36, 62
TOSSED = {
    1: STANDS,
    THROWN: dict(STANDS, turned=8, bend=34, nod=-16, thighs=(30, 18), shins=(6, 0), heels=(0, 10), left=(0.20, -0.18, 0.44), right=(0.20, -0.18, 0.44)),
    7: dict(STANDS, turned=-34, bend=22, nod=18, thighs=(46, 26), shins=(-6, -26), apart=(8, 8), heels=(20, 20), left=(0.40, 0.06, 0.28), right=(0.44, 0.02, 0.22)),
    BACK_LANDS: dict(STANDS, turned=-84, bend=12, nod=26, thighs=(52, 34), shins=(-8, -20), apart=(8, 10), heels=(20, 20), left=(0.48, -0.10, 0.02), right=(0.48, -0.16, 0.02)),
    16: dict(STANDS, turned=-88, bend=4, nod=12, thighs=(30, 14), shins=(-14, -8), apart=(8, 10), heels=(24, 24), left=(0.50, -0.20, -0.06), right=(0.50, -0.24, -0.06)),
    25: dict(STANDS, turned=-87, bend=6, nod=14, thighs=(40, 6), shins=(-46, 0), apart=(6, 10), heels=(10, 24), left=(0.42, -0.34, -0.06), right=(0.30, -0.44, 0.02)),
    SITS: dict(STANDS, turned=-40, bend=34, nod=6, thighs=(72, 62), shins=(-22, -14), apart=(8, 8), left=(0.26, -0.46, -0.20), right=(0.26, -0.46, -0.20)),
    45: dict(STANDS, turned=34, bend=34, nod=-14, thighs=(134, 126), shins=(8, 2), apart=(9, 9), heels=(14, 22), left=(0.18, -0.52, 0.20), right=(0.18, -0.52, 0.20)),
    53: dict(STANDS, turned=26, bend=22, nod=-6, thighs=(76, 68), shins=(0, -4), apart=(6, 6), heels=(4, 8), left=(0.16, -0.52, 0.16), right=(0.16, -0.52, 0.16)),
    TOSSED_ENDS: STANDS,
}


def _between(keys: dict[int, dict], frame: float) -> dict:
    """A smooth curve through all the keys: the body does not stop at each of them."""
    frames = sorted(keys)
    i = max(n for n, f in enumerate(frames) if f <= frame)
    if frames[i] == frame:
        return keys[frame]
    ends = [frames[min(max(i + n, 0), len(frames) - 1)] for n in (-1, 0, 1, 2)]
    long = ends[2] - ends[1]
    part = (frame - ends[1]) / long

    def curve(before: float, start: float, end: float, after: float) -> float:
        slope1 = (end - before) / (ends[2] - ends[0]) * long
        slope2 = (after - start) / (ends[3] - ends[1]) * long
        return (
            start * (1 - part) ** 2 * (1 + 2 * part) + end * part ** 2 * (3 - 2 * part)
            + slope1 * part * (1 - part) ** 2 - slope2 * part ** 2 * (1 - part)
        )

    return {
        name: tuple(curve(*values) for values in zip(*(keys[f][name] for f in ends))) if isinstance(value, tuple)
        else curve(*(keys[f][name] for f in ends)) for name, value in keys[frames[0]].items()
    }


def _take_pose(poser: Poser, pose: dict) -> Matrix:
    """First as if the body stood, and then all of it is turned over. Returns how it was turned."""
    poser.stand()
    for i, side in enumerate(("Left", "Right")):
        _put_leg(poser, side, pose["thighs"][i], pose["shins"][i], pose["apart"][i], pose["heels"][i])
    for name, share in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25)):
        poser.turn(name, pose["bend"] * share, "X")
        poser.turn(name, pose["twist"] * share, "Y")
    for name in ("Neck", "Head"):
        poser.turn(name, pose["nod"] * 0.5, "X")
    for side, out in (("Left", 1), ("Right", -1)):
        aside, up, forward = pose[side.lower()]
        place = poser.place(f"{side}Arm") + Vector((aside * out, up, forward)) * poser.share
        poser.put_hand(side, tuple(place), elbow=(0.8 * out, -0.5, -0.5))
    hips = poser.bone("Hips")
    pivot = Matrix.Translation(hips.head)
    turn = Matrix.Rotation(radians(pose["turned"]), 4, "X")
    hips.matrix = pivot @ turn @ pivot.inverted() @ hips.matrix
    update()
    return turn.to_3x3()


def _on_ground(poser: Poser) -> float:
    """How high the hips are when the lowest part of the body touches the ground."""
    lowest = min(poser.place(name).y - thick * poser.share for name, thick in THICKNESS.items())
    return poser.place("Hips").y - lowest


def _toes(poser: Poser) -> float:
    """How far in front of the hips they are."""
    return (poser.place("LeftToeBase").z + poser.place("RightToeBase").z) / 2 - poser.place("Hips").z


def _arc(frame: float, start: tuple[float, float], top: tuple[float, float], end: tuple[float, float]) -> float:
    """The height of what was thrown up. Each point: frame, height."""
    side = start if frame < top[0] else end
    return top[1] - (top[1] - side[1]) * ((top[0] - frame) / (top[0] - side[0])) ** 2


def _make(poser: Poser, name: str, keys: dict[int, dict], last: int, in_air: tuple[int, int], top: tuple[float, float], stands_from: int) -> object:
    """in_air: the frames between which nothing touches the ground. stands_from: from here on the toes do not move."""
    heights, toes = {}, {}
    for frame in range(1, last + 1):  # first only look how high the hips are
        _take_pose(poser, _between(keys, frame))
        heights[frame], toes[frame] = _on_ground(poser), _toes(poser)
    left, back = in_air
    behind = {frame: toes[last] - toes[max(frame, stands_from)] for frame in range(1, last + 1)}  # of the hips, so that the toes stay

    action = poser.start_action(name)
    for frame in range(1, last + 1):
        turn = _take_pose(poser, _between(keys, frame))
        height = _arc(frame, (left, heights[left]), top, (back, heights[back])) if left < frame < back else heights[frame]
        gone = min(max((frame - left) / (back - left), 0), 1)
        hips = poser.place("Hips")
        poser.shift_hips((0, height - hips.y, behind[frame] * gone))
        if name == "leap" and TOUCHES - 3 < frame < LETS_GO + 3:
            _lean_on_bull(poser, turn, frame)
        poser.save(frame)
    return action


def _lean_on_bull(poser: Poser, turn: Matrix, frame: int) -> None:
    """The open hands come down on its back and push away from it."""
    part = min((frame - TOUCHES + 3) / 3, (LETS_GO + 3 - frame) / 3, 1)
    part = part * part * (3 - 2 * part)
    for side, out in (("Left", 1), ("Right", -1)):
        free = poser.place(f"{side}HandMiddle1")
        wanted = Vector((HANDS_APART * out, BACK_HEIGHT, poser.place(f"{side}Arm").z + 0.06 * (TOUCHES + 2 - frame)))
        poser.put_hand(side, tuple(free.lerp(wanted, part)), elbow=turn @ Vector((0.8 * out, -0.2, -0.6)))


def make_leaps(poser: Poser) -> dict[str, object]:
    return {
        "leap": _make(poser, "leap", LEAP, LEAP_ENDS, (TAKES_OFF, LANDS), (HIGHEST, HIGHEST_HIPS), LANDS),
        "tossed": _make(poser, "tossed", TOSSED, TOSSED_ENDS, (THROWN, BACK_LANDS), (6, 1.12), SITS),
    }

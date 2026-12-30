"""How the Minotaur moves: he breathes, walks, scrapes the ground, runs with his horns down, hits a wall, roars, breaks
a pillar, listens when somebody calls him by his name, falls on his knees, looks at the sky and lies down.

Used by convert_heroine.py inside Blender. Like the fall in hero_death.py, these poses are made of angles.
All of it is played at its own speed, 24 frames a second. shared/minotaur.py and client/scenes/minotaur.py know the moments.
"""
from math import pi, sin

import hero_death
from hero_death import THICKNESS, _middle, _take_pose
from hero_leap import _between
from hero_poses import Poser, update

STANDS = dict(
    hero_death.STANDS, lean=6, bend=16, nod=4, thighs=(8, -4), shins=(-6, -12), apart=(8, 9), heels=(0, 4),
    left=(0.20, -0.50, 0.12), right=(-0.20, -0.50, 0.12),
)
LOW = dict(  # ready to run
    STANDS, lean=34, bend=20, nod=2, thighs=(42, 2), shins=(-22, -34), apart=(9, 10), heels=(4, 26),
    left=(0.30, -0.36, -0.12), right=(-0.30, -0.36, -0.12),
)
SCRAPE_KEYS = {
    1: LOW, 7: dict(LOW, thighs=(44, 34), shins=(-26, -46), heels=(4, 10), nod=-4), 11: dict(LOW, thighs=(44, 30), shins=(-26, -20), heels=(4, 0)),
    19: dict(LOW, thighs=(40, -18), shins=(-20, -58), heels=(4, 50), nod=8), 24: dict(LOW, thighs=(42, -4), shins=(-22, -60), heels=(4, 44)), 29: LOW,
}

# The wall stops him: he is thrown back, falls on one knee and holds his head.
HITS_WALL = dict(LOW, lean=40, bend=26, nod=20, left=(0.24, -0.20, 0.30), right=(-0.24, -0.20, 0.30))
THROWN = dict(STANDS, lean=-12, bend=-10, nod=-18, thighs=(24, -14), shins=(4, -30), heels=(0, 20), left=(0.44, -0.10, 0.24), right=(-0.46, -0.06, 0.20))
ON_KNEE = dict(
    STANDS, lean=20, bend=26, nod=16, thighs=(78, 4), shins=(-10, -100), apart=(14, 8), heels=(0, 76),
    left=(-0.06, -0.12, 0.34), right=(-0.12, -0.55, 0.22),
)
CRASH_KEYS = {
    1: HITS_WALL, 5: THROWN, 13: dict(THROWN, lean=-4, bend=4, nod=6, thighs=(-10, 22), shins=(-30, -8), heels=(18, 0)), 24: ON_KNEE,
    32: dict(ON_KNEE, face_aside=22), 38: dict(ON_KNEE, face_aside=-22), 44: dict(ON_KNEE, face_aside=20), 50: dict(ON_KNEE, face_aside=-14, nod=8), 58: ON_KNEE, 76: STANDS,
}

ROARS = dict(
    STANDS, lean=-6, bend=-14, nod=-30, thighs=(14, -10), shins=(-4, -14), apart=(12, 13), heels=(0, 4),
    left=(0.46, -0.24, 0.10), right=(-0.46, -0.24, 0.10),
)
ROAR_KEYS = {1: STANDS, 9: dict(STANDS, lean=20, bend=26, nod=14, left=(0.16, -0.44, 0.24), right=(-0.16, -0.44, 0.24)), 18: ROARS, 24: dict(ROARS, face_aside=8), 32: dict(ROARS, face_aside=-8), 38: ROARS, 50: STANDS}

# Both fists come down on the pillar. HITS_PILLAR in shared/minotaur.py is frame 19.
FISTS_UP = dict(STANDS, lean=-8, bend=-12, nod=-10, thighs=(20, -14), shins=(-2, -20), heels=(0, 14), left=(0.10, 0.44, 0.06), right=(-0.10, 0.44, 0.06))
FISTS_DOWN = dict(STANDS, lean=24, bend=22, nod=0, thighs=(34, -16), shins=(-18, -34), heels=(0, 34), left=(0.02, 0.02, 0.54), right=(-0.02, 0.02, 0.54))
BREAK_KEYS = {1: STANDS, 12: FISTS_UP, 15: FISTS_UP, 19: FISTS_DOWN, 26: FISTS_DOWN, 42: STANDS}

# Somebody calls him by his name. He stands up straight for the first time, and his hands hang open.
HEARS = dict(STANDS, lean=0, bend=2, nod=-6, thighs=(3, -2), shins=(-3, -5), heels=(0, 0), left=(0.15, -0.55, 0.06), right=(-0.15, -0.55, 0.06), face_aside=16)
HEAR_KEYS = {1: STANDS, 8: dict(HEARS, face_aside=0, nod=-10), 26: HEARS, 46: dict(HEARS, face_aside=-10, nod=-2), 62: dict(HEARS, face_aside=-6, nod=6), 78: STANDS}

# The roof has fallen on him.
STRUCK = dict(STANDS, lean=26, bend=30, nod=30, thighs=(34, 14), shins=(-30, -40), heels=(6, 24), left=(0.16, 0.06, 0.20), right=(-0.16, 0.06, 0.20))
KNEELS = dict(STANDS, lean=16, bend=24, nod=24, thighs=(8, 4), shins=(-101, -103), apart=(10, 10), heels=(74, 78), left=(0.20, -0.52, 0.12), right=(-0.20, -0.52, 0.12))
ON_HANDS = dict(
    KNEELS, lean=60, bend=24, nod=26, thighs=(14, 10), shins=(-101, -103), heels=(84, 88), left=(0.10, -0.55, 0.14), right=(-0.10, -0.55, 0.14),
)
FALL_KEYS = {1: STANDS, 7: STRUCK, 24: KNEELS, 33: dict(ON_HANDS, bend=28), 40: ON_HANDS, 48: dict(ON_HANDS, bend=26, nod=30), 58: ON_HANDS}
BREATHES_KEYS = {1: ON_HANDS, 25: dict(ON_HANDS, bend=27, nod=29), 49: ON_HANDS}

# He raises his head and sees the stars.
SEES_SKY = dict(
    KNEELS, lean=-4, bend=-10, nod=-46, thighs=(16, 12), shins=(-101, -103), heels=(84, 88), left=(0.18, -0.52, 0.10), right=(-0.18, -0.52, 0.10),
)
LOOK_UP_KEYS = {1: ON_HANDS, 22: dict(ON_HANDS, nod=0), 44: dict(KNEELS, lean=22, bend=12, nod=-26, thighs=(16, 12)), 78: SEES_SKY, 96: dict(SEES_SKY, nod=-49)}
SKY_KEYS = {1: dict(SEES_SKY, nod=-49), 37: dict(SEES_SKY, nod=-46, bend=-8), 73: dict(SEES_SKY, nod=-49)}

SINKS = dict(SEES_SKY, lean=12, bend=18, nod=-14, thighs=(40, 36), shins=(-102, -103), heels=(90, 94))
TIPS = dict(hero_death.TIPS, nod=-4, face_aside=20)
LIES = dict(hero_death.LIES, nod=-16, face_aside=70)
LIE_KEYS = {1: dict(SEES_SKY, nod=-49), 34: SINKS, 58: TIPS, 84: LIES, 96: LIES}


def _make(poser: Poser, name: str, keys: dict[int, dict], held_by=("LeftToeBase", "RightToeBase"), knees_from: int = 10_000) -> object:
    """What stands on the ground does not slide: the toes, and from the frame knees_from the knees."""
    action, held = poser.start_action(name), None
    joints = held_by
    for frame in range(1, max(keys) + 1):
        _take_pose(poser, _between(keys, frame))
        if frame == knees_from:
            joints = ("LeftLeg", "RightLeg")
            held = knees
        now = _middle(poser, joints)
        held = held or now
        lowest = min(poser.place(joint).y - thick for joint, thick in THICKNESS.items())
        poser.shift_hips((held.x - now.x, -lowest, held.z - now.z))
        knees = _middle(poser, ("LeftLeg", "RightLeg"))
        poser.save(frame)
    return action


def _breathe(poser: Poser) -> object:
    """Heavily, with the whole chest, and he looks around with a slow head."""
    action, frames = poser.start_action("idle_minotaur"), 120
    for frame in range(0, frames + 1, 3):
        phase = 2 * pi * frame / frames
        breath = sin(3 * phase)
        _take_pose(poser, dict(
            STANDS, bend=16 - 3 * breath, nod=5 + 2 * breath, face_aside=14 * sin(phase),
            left=(0.20 + 0.008 * breath, -0.50 + 0.012 * breath, 0.12), right=(-0.20 - 0.008 * breath, -0.50 + 0.012 * breath, 0.12),
        ))
        lowest = min(poser.place(joint).y - thick for joint, thick in THICKNESS.items())
        poser.shift_hips((0, -lowest, 0))
        poser.save(frame + 1)
    return action


def _leaning(poser: Poser, name: str, source, lean: float, bend: float, nod: float, arms: float) -> object:
    """The same steps as in another movement, but the trunk leans forward."""
    first, last = (int(frame) for frame in source.frame_range)
    poser.armature.animation_data.action = source
    poses = []
    for frame in range(first, last + 1):
        poser.scene.frame_set(frame)
        poses.append({b.name: b.matrix_basis.copy() for b in poser.bones})
    action = poser.start_action(name)
    for i, pose in enumerate(poses):
        for b in poser.bones:
            b.matrix_basis = pose[b.name]
        update()
        poser.turn("Hips", lean, "X")
        for side in ("Left", "Right"):
            poser.turn(f"{side}UpLeg", -lean, "X")  # the legs do what they did
        for part, share in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25)):
            poser.turn(part, bend * share, "X")
        for part in ("Neck", "Head"):
            poser.turn(part, nod / 2, "X")
        for side, out in (("Left", 1), ("Right", -1)):
            poser.turn(f"{side}Arm", arms, "X")
            poser.turn(f"{side}Arm", 10 * out, "Z")
        poser.save(first + i)
    return action


def make_minotaur_moves(poser: Poser, walk, run) -> dict[str, object]:
    return {
        "walk_minotaur": _leaning(poser, "walk_minotaur", walk, lean=6, bend=14, nod=-8, arms=-4),
        "charge": _leaning(poser, "charge", run, lean=30, bend=24, nod=-22, arms=20),
        "idle_minotaur": _breathe(poser),
        "scrape": _make(poser, "scrape", SCRAPE_KEYS, held_by=("LeftToeBase", "LeftToeBase")),
        "crash": _make(poser, "crash", CRASH_KEYS),
        "bellow": _make(poser, "bellow", ROAR_KEYS),
        "break": _make(poser, "break", BREAK_KEYS),
        "hear": _make(poser, "hear", HEAR_KEYS),
        "collapse": _make(poser, "collapse", FALL_KEYS, knees_from=24),
        "on_hands": _make(poser, "on_hands", BREATHES_KEYS, held_by=("LeftLeg", "RightLeg")),
        "look_up": _make(poser, "look_up", LOOK_UP_KEYS, held_by=("LeftLeg", "RightLeg")),
        "see_sky": _make(poser, "see_sky", SKY_KEYS, held_by=("LeftLeg", "RightLeg")),
        "lie_down": _make(poser, "lie_down", LIE_KEYS, held_by=("LeftLeg", "RightLeg")),
    }

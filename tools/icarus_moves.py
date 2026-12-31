"""How Icarus sits under a tree, with one knee up and the wings behind him, and how he flies and falls.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi, radians, sin

from hero_moves import run_like_recorded
from hero_poses import X, Y, Z, Poser, update
from mathutils import Matrix, Vector

SECONDS, EVERY = 9, 6  # how long until it repeats, and frames between the saved poses
HIPS_DOWN, HIPS_BACK, LEANS_BACK = 0.80, -0.06, 14  # tiles, and degrees
KNEE_UP_FOOT, LYING_FOOT = Vector((0.10, 0, 0.62)), Vector((-0.10, 0.075, 0.80))
ON_KNEE, ON_THIGH = Vector((0.01, 0.075, 0.03)), Vector((-0.01, 0.10, 0.02))  # from the middle of each
LAP_TURNS = 60  # degrees: the cloth between his thighs
WINGS_UP, WINGS_OUT = 45, 26  # degrees: how far they are turned from his back


def _bump(phase: float, start: float, end: float) -> float:
    """Goes from 0 to 1 and back between two moments."""
    return sin(pi * (phase - start) / (end - start)) ** 2 if start < phase < end else 0.0


def make_sitting(poser: Poser) -> dict[str, object]:
    action = poser.start_action("sit")
    frames = SECONDS * poser.scene.render.fps // EVERY * EVERY
    for frame in range(0, frames + 1, EVERY):
        phase = frame / frames % 1
        breath = sin(2 * pi * phase * 3)
        poser.stand()
        poser.shift_hips((0, -HIPS_DOWN, HIPS_BACK))
        poser.turn("Hips", -LEANS_BACK, X)
        poser.turn("Spine1", LEANS_BACK * 0.9 + 0.8 * breath, X)
        poser.turn("Spine2", 6 + 0.6 * breath, X)
        poser.plant_foot("Left", KNEE_UP_FOOT, out=4)
        lay_right_leg(poser)
        poser.turn("Lap", -LAP_TURNS, X)
        aside = 26 * _bump(phase, 0.05, 0.40) - 20 * _bump(phase, 0.38, 0.62)
        up = 26 * _bump(phase, 0.62, 0.98)
        poser.turn("Neck", 0.4 * aside, Y)
        poser.turn("Head", 0.6 * aside, Y)
        poser.turn("Neck", -0.35 * up, X)
        poser.turn("Head", -0.65 * up, X)
        thigh = (poser.place("RightUpLeg") + poser.place("RightLeg")) / 2
        poser.put_hand("Left", poser.place("LeftLeg") + ON_KNEE, elbow=(0.9, -0.5, -0.3))
        poser.put_hand("Right", thigh + ON_THIGH, elbow=(-0.9, -0.2, -0.4))
        for side, sign in (("Left", 1), ("Right", -1)):
            poser.turn(f"{side}Wing", WINGS_UP + 1.5 * breath, X)
            poser.turn(f"{side}Wing", sign * WINGS_OUT, Y)
            poser.turn(f"{side}Wing", sign * 6 * cos(2 * pi * phase) * 0.3, Z)
        poser.save(frame + 1)
    return {"sit": action}


def lay_right_leg(poser: Poser) -> None:
    """The right leg lies almost straight, its heel is on the ground and the toes look up."""
    poser._bend("RightLeg", LYING_FOOT, Vector((-0.35, 1, 0)))
    foot = poser.bone("RightFoot")
    turned = Matrix.Rotation(radians(-14), 3, Y) @ Matrix.Rotation(radians(-62), 3, X) @ poser.foot_turns["Right"]
    foot.matrix = Matrix.Translation(foot.head) @ turned.to_4x4()


# --- He flies ---

# How the bones of an open wing are turned, in degrees and in the plane of his back. Every one is turned from its parent.
OPEN = {"Wing": -40, "RootFan": 46, "BendFan": 60, "OuterWing": 117, "FirstFan": -54, "LastFan": -8}
HOLDS_ROD_AT = 0.30  # part of the outer rod
STAND_UP_AT = 0.33  # tiles: he stands up so far in front of the place where he sat
FLIES_PITCHED, FALLS_PITCHED, LIES_PITCHED = 66, -62, -68  # degrees; 90 = the face looks straight down
BEAT, DOWNSTROKE = 0.95, 0.44  # seconds of one beat, and the part of it when the wings go down
FALL, LIES = 0.9, 4.0  # seconds until they repeat


def spread_wings(poser: Poser, how_much: float, back: float = 0.0, tips_back: float = 0.0, aside: float = 0.0) -> None:
    """how_much: 0 = folded, 1 = open. back: degrees behind his back, and with a minus in front of his chest.

    tips_back: how much more the outer half goes there. aside: degrees that both wings lean to his right.
    """
    for side, sign in (("Left", 1), ("Right", -1)):
        for name, turned in OPEN.items():
            bone = poser.bone(side + name)
            rest = bone.bone.matrix_local.to_3x3()
            wanted = Matrix.Rotation(radians(sign * turned * how_much + (aside if name == "Wing" else 0)), 3, Z)
            around = {"Wing": back, "OuterWing": tips_back}.get(name, 0)
            wanted = Matrix.Rotation(radians(sign * around), 3, Y) @ wanted
            bone.matrix_basis = (rest.inverted() @ wanted @ rest).to_4x4()
    update()


def _wings_as_sitting(poser: Poser) -> None:
    spread_wings(poser, 0)
    for side, sign in (("Left", 1), ("Right", -1)):
        poser.turn(f"{side}Wing", WINGS_UP, X)
        poser.turn(f"{side}Wing", sign * WINGS_OUT, Y)
        poser.turn(f"{side}Wing", sign * 1.8, Z)


def _chest(poser: Poser) -> Matrix:
    """How his chest is turned now."""
    return poser.bone("Spine2").matrix.to_3x3().normalized() @ poser.standing_turns["Spine2"].transposed()


def hold_rods(poser: Poser, sides=("Left", "Right")) -> None:
    """The hands move the wings."""
    chest = _chest(poser)
    for side in sides:
        sign = 1 if side == "Left" else -1
        start, end = poser.place(f"{side}OuterWing"), poser.place(f"{side}LastFan")
        poser.put_hand(side, start.lerp(end, HOLDS_ROD_AT) + chest @ Vector((0, 0.012, 0.012)), end - start,
                       elbow=chest @ Vector((sign * 0.1, -0.6, -0.8)), closed=0.9, thumb=1)


def _bones_of(poser: Poser, *words: str) -> list:
    return [b for b in poser.bones if any(b.name.startswith(f"mixamorig:{word}") for word in words)]


def _mixed(bones: list, one, other, part: float) -> None:
    """Pose the bones in two ways and leave them between both."""
    if part < 1:
        one()
        before = [b.matrix_basis.copy() for b in bones]
    if part > 0:
        other()
    if 0 < part < 1:
        for b, old in zip(bones, before):
            b.matrix_basis = old.lerp(b.matrix_basis, part)
        update()


# Seconds: hips from standing, hips and chest forward, both feet, how much the right foot stands and not lies,
# heel of the right foot, head up, what each hand does, how far the wings are open and turned back.
RISE = (
    (0.00, (0, -HIPS_DOWN, HIPS_BACK), -LEANS_BACK, 19, 0.62, 0.62, 0.0, 0, 0, "knee", "thigh", 0.0, 0),
    (0.35, (0, -HIPS_DOWN, 0.00), -4, 26, 0.50, 0.45, 0.6, 20, 4, "knee", "thigh", 0.0, 0),
    (0.75, (0, -0.72, 0.08), 18, 26, 0.42, 0.24, 1.0, 34, 12, "reach", "reach", 0.0, 10),
    (1.20, (0, -0.42, 0.27), 34, 26, 0.42, 0.24, 1.0, 22, 14, "push", "push", 0.0, 14),
    (1.70, (0, -0.10, 0.32), 14, 12, 0.42, 0.24, 1.0, 6, 6, "hang", "hang", 0.0, 10),
    (2.10, (0, -0.02, STAND_UP_AT), 0, 2, 0.42, 0.24, 1.0, 0, 6, "hang", "hang", 0.0, 6),
    (2.70, (0, -0.03, STAND_UP_AT), 0, -3, 0.42, 0.24, 1.0, 0, 14, "rod", "rod", 0.7, 14),
    (3.05, (0, -0.03, STAND_UP_AT), 0, -4, 0.42, 0.24, 1.0, 0, 16, "rod", "rod", 1.0, 20),
    (3.30, (0, -0.07, STAND_UP_AT), 4, 6, 0.42, 0.24, 1.0, 0, 8, "rod", "rod", 1.0, -26),
    (3.60, (0, -0.02, STAND_UP_AT), 0, -4, 0.42, 0.24, 1.0, 0, 14, "rod", "rod", 0.9, 22),
    (3.85, (0, -0.07, STAND_UP_AT), 4, 6, 0.42, 0.24, 1.0, 0, 8, "rod", "rod", 1.0, -28),
    (4.20, (0, -0.03, STAND_UP_AT), 4, 2, 0.42, 0.24, 1.0, 0, 8, "rod", "rod", 0.95, 14),
)


def _make_rise(poser: Poser) -> object:
    action = poser.start_action("rise")
    fps = poser.scene.render.fps
    for frame in range(round(RISE[-1][0] * fps) + 1):
        now = frame / fps
        n = next((i for i in range(len(RISE) - 1) if now <= RISE[i + 1][0]), len(RISE) - 2)
        before, after = RISE[n], RISE[n + 1]
        part = min((now - before[0]) / (after[0] - before[0]), 1)
        part = part * part * (3 - 2 * part)

        def between(i):
            return before[i] + (after[i] - before[i]) * part

        poser.stand()
        hips = Vector(before[1]).lerp(Vector(after[1]), part)
        poser.shift_hips(hips)
        poser.turn("Hips", between(2), X)
        for name, share in (("Spine", 0.2), ("Spine1", 0.45), ("Spine2", 0.35)):
            poser.turn(name, between(3) * share, X)
        for name, share in (("Neck", 0.4), ("Head", 0.6)):
            poser.turn(name, -share * (between(8) + 0.75 * max(between(2) + between(3) - 8, 0)), X)
        poser.plant_foot("Left", Vector((0.10, 0, between(4))), out=4)
        _mixed(_bones_of(poser, "RightUpLeg", "RightLeg", "RightFoot", "RightToe"), lambda: _lay_leg(poser),
               lambda: poser.plant_foot("Right", Vector((-0.10, 0, between(5))), between(7), out=8), between(6))
        poser.turn("Lap", -LAP_TURNS * min(max(-hips.y / HIPS_DOWN, 0), 1), X)

        spread = between(11)
        sits = max(1 - now / 1.2, 0)
        _mixed(_bones_of(poser, *(side + name for side in ("Left", "Right") for name in OPEN)),
               lambda: _wings_as_sitting(poser), lambda: spread_wings(poser, spread, between(12), 0.3 * between(12)), 1 - sits)
        for side, i in (("Left", 9), ("Right", 10)):
            _mixed(_bones_of(poser, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", f"{side}Grip"),
                   lambda: _put_hand(poser, side, before[i]), lambda: _put_hand(poser, side, after[i]), part)
        poser.save(frame + 1)
    return action


def _put_hand(poser: Poser, side: str, where: str) -> None:
    sign = 1 if side == "Left" else -1
    if where == "rod":
        hold_rods(poser, (side,))
        return
    for b in _bones_of(poser, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", f"{side}Grip"):
        b.matrix_basis = poser.standing[b.name]
    update()
    if where == "knee":
        poser.put_hand(side, poser.place(f"{side}Leg") + ON_KNEE, elbow=(sign * 0.9, -0.5, -0.3))
    elif where == "thigh":
        middle = (poser.place(f"{side}UpLeg") + poser.place(f"{side}Leg")) / 2
        poser.put_hand(side, middle + ON_THIGH, elbow=(sign * 0.9, -0.2, -0.4))
    elif where == "reach":  # forward over the knees, to keep the balance
        poser.put_hand(side, poser.place(f"{side}Arm") + Vector((sign * 0.05, -0.04, 0.46)), elbow=(sign * 0.6, -0.8, 0))
    elif where == "push":  # on the thigh, just above the knee
        above_knee = poser.place(f"{side}UpLeg").lerp(poser.place(f"{side}Leg"), 0.80)
        poser.put_hand(side, above_knee + Vector((sign * 0.015, 0.085, 0)), elbow=(sign * 0.9, 0.1, -0.5))


def _beat(phase: float) -> float:
    """From 1 (the wings are up, behind his back) to -1 and again to 1. They go down quicker than up."""
    if phase < DOWNSTROKE:
        return cos(pi * phase / DOWNSTROKE)
    return -cos(pi * (phase - DOWNSTROKE) / (1 - DOWNSTROKE))


def make_flying(poser: Poser) -> dict[str, object]:
    """His father only flies."""
    return {"fly": _make_fly(poser)}


def _make_fly(poser: Poser) -> object:
    action = poser.start_action("fly")
    frames = round(BEAT * poser.scene.render.fps)
    for frame in range(frames + 1):
        phase = frame / frames % 1
        beat, late = _beat(phase), _beat((phase - 0.10) % 1)
        folded = sin(pi * (phase - DOWNSTROKE) / (1 - DOWNSTROKE)) if phase > DOWNSTROKE else 0
        poser.stand()
        poser.shift_hips((0, -0.055 * _beat((phase - 0.16) % 1), 0))
        poser.turn("Hips", FLIES_PITCHED + 4 * late, X)
        poser.turn("Spine1", -5 - 4 * beat, X)
        poser.turn("Spine2", -5 - 3 * beat, X)
        poser.turn("Neck", -16, X)
        poser.turn("Head", -20 + 3 * late, X)
        for side, sign in (("Left", 1), ("Right", -1)):
            kick = sin(2 * pi * phase + (0 if sign > 0 else pi))
            poser.turn(f"{side}UpLeg", 6 + 7 * kick + 5 * late, X)
            poser.turn(f"{side}Leg", 14 - 9 * kick, X)
            poser.turn(f"{side}Foot", 42, X)
        spread_wings(poser, 1 - 0.24 * folded, -10 + 34 * beat, 22 * (late - beat) - 6)
        hold_rods(poser)
        poser.save(frame + 1)
    return action


def _make_fall(poser: Poser) -> object:
    """On his back. The air pushes the wings, the arms and the legs up."""
    action = poser.start_action("fall")
    frames = round(FALL * poser.scene.render.fps)
    for frame in range(frames + 1):
        turn = 2 * pi * (frame / frames % 1)
        poser.stand()
        poser.turn("Hips", FALLS_PITCHED + 9 * sin(turn), X)
        poser.turn("Hips", 10 * cos(turn), Z)
        poser.turn("Spine1", 12 + 5 * sin(turn + 1), X)
        poser.turn("Spine2", 8, X)
        poser.turn("Head", 14 + 5 * sin(2 * turn), X)
        for side, sign, late in (("Left", 1, 0), ("Right", -1, pi)):
            poser.turn(f"{side}UpLeg", -34 - 22 * sin(2 * turn + late), X)
            poser.turn(f"{side}UpLeg", sign * 9, Y)
            poser.turn(f"{side}Leg", 48 + 26 * sin(2 * turn + late + 1.2), X)
        spread_wings(poser, 0.62 + 0.05 * sin(3 * turn), -42 + 6 * sin(2 * turn), -16 + 9 * sin(3 * turn + 1), 5 * cos(turn))
        chest = _chest(poser)
        for side, sign, late in (("Left", 1, 0), ("Right", -1, 2.2)):
            around = 2 * turn * sign + late
            reach = Vector((sign * (0.24 + 0.10 * cos(around)), 0.20 + 0.14 * sin(around), 0.36))
            poser.put_hand(side, poser.place(f"{side}Arm") + chest @ reach, elbow=chest @ Vector((sign, -0.6, -0.2)))
        poser.save(frame + 1)
    return action


def _make_lie(poser: Poser) -> object:
    """In a bush: the back and the legs are on it. He shows the sky with one hand. The hips are as high as on flat ground."""
    action = poser.start_action("lie")
    every = 4
    frames = round(LIES * poser.scene.render.fps) // every * every
    for frame in range(0, frames + 1, every):
        turn = 2 * pi * (frame / frames % 1)
        breath = sin(3 * turn)
        poser.stand()
        poser.shift_hips((0, -0.80, 0))
        poser.turn("Hips", LIES_PITCHED, X)
        poser.turn("Spine1", 12 + breath, X)
        poser.turn("Spine2", 12 + breath, X)
        poser.turn("Neck", 14, X)
        poser.turn("Head", 10 + 4 * sin(turn), X)
        poser.turn("Head", 8 * sin(turn), Y)
        for side, sign, thigh, shin in (("Left", 1, -34, 50 + 9 * sin(2 * turn)), ("Right", -1, -16, 34)):
            poser.turn(f"{side}UpLeg", thigh, X)
            poser.turn(f"{side}UpLeg", sign * 12, Y)
            poser.turn(f"{side}Leg", shin, X)
            poser.turn(f"{side}Foot", 18, X)
        spread_wings(poser, 0.95, -14, -10, -4)
        chest = _chest(poser)
        points = Vector((0.20 + 0.07 * sin(2 * turn), 0.40, 0.24 + 0.02 * breath))
        poser.put_hand("Left", poser.place("LeftArm") + chest @ points, elbow=chest @ Vector((1, -0.6, 0)))
        poser.put_hand("Right", poser.place("Spine2") + chest @ Vector((-0.06, -0.05, 0.16)), elbow=chest @ Vector((-1, -0.5, 0)))
        poser.save(frame + 1)
    return action


def make_flight(poser: Poser) -> dict[str, object]:
    """He gets up and tries the wings, runs, flies, falls on his back and lies in a bush."""
    def run_with_wings(phase: float) -> None:
        shakes = sin(4 * pi * phase)
        spread_wings(poser, 0.95, 16 + 9 * shakes, 6 * sin(4 * pi * phase - 1))
        hold_rods(poser)

    return {
        "rise": _make_rise(poser), "run_up": run_like_recorded(poser, "run_up", run_with_wings),
        "fly": _make_fly(poser), "fall": _make_fall(poser), "lie": _make_lie(poser),
    }

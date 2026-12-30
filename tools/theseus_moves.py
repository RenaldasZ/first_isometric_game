"""How Theseus sits against a wall in the labyrinth: the wounded leg lies straight, and he holds it above the bandage.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from dataclasses import dataclass
from math import pi, sin

from hero_outfit import smooth
from hero_poses import X, Y, Z, Poser
from icarus_moves import LAP_TURNS, lay_right_leg
from mathutils import Vector

HIPS_DOWN, HIPS_BACK, LEANS_BACK = 0.80, -0.06, 20  # tiles, and degrees
KNEE_UP_FOOT = Vector((0.12, 0, 0.45))
ON_WOUNDED_KNEE = Vector((-0.022, 0.082, 0.022))  # from the right knee: between the cloth and the bandage
WRIST_ON_KNEE = Vector((-0.045, 0.035, 0.115))  # from the left knee: the hand hangs in front of it
ON_BANDAGE = Vector((-0.02, 0.088, 0.105))  # from the right knee: where the right hand goes when it hurts
SITS, TALKS = 12, 4  # seconds until each of them repeats
LAUGHS = 3.6  # seconds, only once; see client/scenes/theseus.py


@dataclass
class Moment:
    breath: float = 0.0
    listens: float = 0.0  # 1 = the head is turned to the left, to the dark
    looks_at_leg: float = 0.0
    looks_up: float = 0.0  # at somebody who stands
    shakes: float = 0.0  # the chest, from laughing
    hurts: float = 0.0  # 1 = he leans forward and holds the leg with both hands


def _bump(phase: float, start: float, end: float) -> float:
    """Goes from 0 to 1 and back between two moments."""
    return sin(pi * (phase - start) / (end - start)) ** 2 if start < phase < end else 0.0


def _sit(poser: Poser, now: Moment) -> None:
    poser.stand()
    poser.shift_hips((0, -HIPS_DOWN, HIPS_BACK))
    poser.turn("Hips", -LEANS_BACK, X)
    leg = max(now.looks_at_leg, now.hurts)
    poser.turn("Spine1", LEANS_BACK * 0.45 + 0.8 * now.breath + 3 * now.looks_at_leg + 13 * now.hurts + 1.6 * now.shakes, X)
    poser.turn("Spine2", 5 + 0.7 * now.breath + 3 * now.looks_at_leg + 9 * now.hurts + 2.2 * now.shakes, X)
    poser.turn("Spine2", -3, Z)
    poser.plant_foot("Left", KNEE_UP_FOOT, out=8)
    lay_right_leg(poser)
    poser.turn("Lap", -LAP_TURNS, X)
    for name, share in (("Neck", 0.4), ("Head", 0.6)):
        poser.turn(name, share * (34 * now.listens - 14 * leg), Y)
        poser.turn(name, share * (-6 + 22 * leg - 17 * now.looks_up - 2.5 * now.shakes), X)
    knee = poser.place("RightLeg")
    poser.put_hand("Right", knee + ON_WOUNDED_KNEE.lerp(ON_BANDAGE, now.hurts), elbow=(-0.9, -0.1, -0.5))
    rests, holds = poser.place("LeftLeg") + WRIST_ON_KNEE, knee + Vector((0.03, 0.092, 0.020))
    over = Vector((0, 0.10 * sin(pi * now.hurts), 0))  # the hand goes over the knees, not through them
    poser.put_hand("Left", rests.lerp(holds, now.hurts) + over, elbow=(0.9, -0.3, -0.2))


def make_wounded_sitting(poser: Poser) -> dict[str, object]:
    fps = poser.scene.render.fps

    def make(name: str, seconds: float, every: int, moment_at) -> object:
        action = poser.start_action(name)
        frames = round(seconds * fps) // every * every
        for frame in range(0, frames + 1, every):
            _sit(poser, moment_at(frame / frames))
            poser.save(frame + 1)
        return action

    def alone(phase: float) -> Moment:
        phase %= 1
        return Moment(breath=sin(2 * pi * phase * 4), listens=_bump(phase, 0.05, 0.42), looks_at_leg=_bump(phase, 0.50, 0.92))

    def talking(phase: float) -> Moment:
        return Moment(breath=sin(2 * pi * phase), looks_up=1)

    def laughing(phase: float) -> Moment:
        """He laughs, and that hurts. The end is the beginning of talking."""
        now = phase * LAUGHS
        laughter = smooth(0.0, 0.25, now) * smooth(1.35, 1.0, now)
        hurts = smooth(1.05, 1.45, now) * smooth(3.5, 2.6, now)
        return Moment(shakes=laughter * (0.6 + sin(2 * pi * 4 * now)), hurts=hurts, looks_up=1 - 0.7 * hurts)

    return {
        "sit_wounded": make("sit_wounded", SITS, 6, alone),
        "sit_talk": make("sit_talk", TALKS, 6, talking),
        "sit_laugh": make("sit_laugh", LAUGHS, 2, laughing),
    }

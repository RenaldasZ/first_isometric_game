"""Peaceful work: raking hay, pulling out vegetables and taking the pitchfork that leans on the house.

The movements are copied from recordings of real people, only his raking is made by hand.
The body and the legs follow the recording. The hands are brought to the things of our game.
Used by hero_moves.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, radians, sin
from pathlib import Path

from follow_recording import FEET_OUT, Follower
from hero_poses import Poser
from mathutils import Vector
from recordings import FRAMES_PER_SECOND, Recording

RECORDED = Path(__file__).parent / "recorded"
FLAT = Vector((1, 0, 1))
UPRIGHT = (0, 1, 0.02)
SIDES = {"Left": 1, "Right": -1}

# Raking. Both ways take the same time, and the prongs are pulled at the same moments.
RAKE_FRAMES = 32
FORK_LENGTH = 1.14  # tiles from the right hand to the prongs, as in client/world/character.py

# She rakes like the recorded person. One stroke: the hands go up and forward, down, and pull back.
RAKE_PIECE = (1056, 104, 28)
FORK_ASIDE = 34  # degrees; the pitchfork points to the right, so its other end passes the body on the left
BETWEEN_HANDS = 0.46  # tiles; when they are closer, the left wrist has to turn too far
LEFT_ELBOW = (1, 0.5, -0.5)  # out to the side, for the same reason
MORE_LEAN = 15  # degrees; the person held nothing, so the back was too straight
CHEST_TURN = 20  # degrees to the left, so that the right hand reaches farther
RAKE_FEET_OUT = {"Left": 4, "Right": 32}  # degrees; the back foot stands across
STRIDE = 0.12  # tiles from the middle to each foot
PRONGS_UP = 0.16  # how high the prongs are lifted on their way forward

# He pulls like someone who pulls a rope: the left hand is in front, the right one is near his ribs,
# and the end of the shaft passes his right shoulder. The left foot is in front, the right one holds his weight.
# Every line goes from 0 to 1 during a stroke. First the hips move, then the back, and the arms come last.
HIS_HANDS = 0.30  # tiles between the hands
HIS_SLIDE = 0.30  # tiles; how much farther from the prongs the right hand is, as in client/world/looks.py
HIS_ASIDE = 14  # degrees; the pitchfork points to the left, so its other end passes the body on the right
HIS_ARM = 0.545  # tiles from the left shoulder to the left hand at most
HIS_FEET = {"Left": ((0.03, 0, 0.25), 4), "Right": ((-0.11, 0, -0.27), 36)}  # places and degrees outward
HIS_YAW = -30  # degrees; the hips are turned to the right
HIS_WEIGHT = {0: 0, 0.12: 0, 0.44: 1, 0.52: 1, 0.80: 0, 1: 0}  # 0 = on the back leg, 1 = on the front leg
HIS_BACK = {0: 0, 0.14: 0, 0.47: 1, 0.55: 1, 0.86: 0, 1: 0}  # 0 = upright, 1 = bent forward
HIS_REACH = {0: 0, 0.10: 0, 0.45: 1, 0.57: 1, 0.90: 0, 1: 0}  # 0 = the hand is at the side, 1 = far in front
HIS_LIFT = {0: 0, 0.20: 1, 0.36: 0.8, 0.50: 0, 1: 0}  # the prongs above the ground
LOOKS_DOWN = 30  # degrees; he keeps his eyes on the hay

# Pulling out a vegetable. The seconds of our movement, and of the recording at the same moment.
PICK_TIMES = {0: 0.75, 0.75: 2.05, 1.05: 2.62, 1.75: 3.70, 2.2: 3.90}
PICK_HANDS = {  # seconds: how much the hands do our work, and where they are (each hand is a little to its side)
    0: (0, 0.045, 0.50, 0.55), 0.3: (0.2, 0.045, 0.50, 0.55), 0.68: (1, 0.045, 0.30, 0.63), 0.8: (1, 0.045, 0.30, 0.63),
    1.05: (1, 0.045, 0.41, 0.57), 1.6: (1, 0.05, 1.00, 0.50), 1.85: (1, 0.09, 1.20, 0.58), 1.95: (1, 0.10, 1.20, 0.58),
    2.2: (0, 0.12, 1.00, 0.40),
}
PICK_CLOSED = {0: 0, 0.66: 0.2, 0.78: 1, 1.80: 1, 1.88: 0, 2.2: 0}
PICK_STEP = {0: 0, 0.4: 1, 1.75: 1, 2.15: 0}  # the left foot comes nearer to the bed, and goes back
STEP_LENGTH, STEP_HEIGHT = 0.34, 0.07

# Taking the pitchfork: a step, a hand on the shaft, and back with it.
TAKE_TIMES = {0: 1.25, 0.5: 1.85, 0.62: 1.90}
STAND_UP_TIMES = {0.55: 4.50, 1.0: 5.00, 1.12: 5.05}  # another moment of the same recording
TAKE_STEP = {0: 0, 0.4: 1, 0.68: 1, 1.08: 0}


def _at(keys: dict, time: float):
    """The value at this moment, between the nearest two that are given. It starts and stops gently."""
    times = sorted(keys)
    before = max((t for t in times if t <= time), default=times[0])
    after = min((t for t in times if t >= time), default=times[-1])
    part = (time - before) / (after - before) if after > before else 0
    part = part * part * (3 - 2 * part)
    a, b = keys[before], keys[after]
    if isinstance(a, tuple):
        return tuple(x + (y - x) * part for x, y in zip(a, b))
    return a + (b - a) * part


def _evenly(keys: dict, time: float) -> float:
    """The same, but at an even speed: the recorded person already starts and stops like a human."""
    times = sorted(keys)
    time = min(max(time, times[0]), times[-1])
    before = max(t for t in times if t <= time)
    after = min(t for t in times if t >= time)
    return keys[before] + (keys[after] - keys[before]) * ((time - before) / (after - before) if after > before else 0)


def _elbow(poser: Poser, side: str) -> Vector:
    """Where the elbow of the recorded person points."""
    shoulder, elbow, hand = (poser.place(f"{side}{part}") for part in ("Arm", "ForeArm", "Hand"))
    along = (hand - shoulder).normalized()
    away = elbow - shoulder
    away -= along * away.dot(along)
    usual = Vector((0.6 * SIDES[side], -0.7, -0.4))
    return usual + away.normalized() * min(away.length / 0.05, 2) if away.length > 0.001 else usual


def rake_gently(poser: Poser) -> object:
    """A stroke ends as it starts, so several strokes in a row look like one movement."""
    # The person had the left hand in front, and our heroine has the right one.
    follower = Follower(poser, Recording(RECORDED / "rake.bvh", is_mirrored=True), *RAKE_PIECE, stands=True)
    sink = follower.find_sink(12)
    feet = follower.average_feet(sink)
    action = poser.start_action("rake")
    for frame in range(RAKE_FRAMES + 1):
        phase = frame / RAKE_FRAMES % 1
        moment = follower.moment(phase)
        moment.hips.x *= 0.4  # the person walked a little to the side while raking
        follower.apply(moment, sink + 0.03)
        for name, part in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25), ("Neck", -0.3), ("Head", -0.2)):
            poser.turn(name, MORE_LEAN * part, "X")
            poser.turn(name, CHEST_TURN * part, "Y")
        for side, (place, heel) in feet.items():
            # A pitchfork is heavier than the rake of that person, so the feet stand farther from each other.
            poser.plant_foot(side, place + Vector((0, 0, STRIDE * SIDES[side])), heel, RAKE_FEET_OUT[side])
        front = poser.place("RightGrip")
        # The person had no real rake: the hands were high and came very near to the body.
        front = Vector((front.x * 0.4 + 0.06, 0.82 + (front.y - 0.90) * 0.4, 0.20 + front.z * 0.52))
        lifted = _at({0: 0.6, 0.18: 1, 0.36: 0.7, 0.5: 0, 0.88: 0, 1: 0.6}, phase) * PRONGS_UP
        way = _shaft_way(poser, front, lifted, FORK_LENGTH, -FORK_ASIDE)
        poser.put_hand("Right", front, way)
        poser.put_hand("Left", front - way * BETWEEN_HANDS, way, LEFT_ELBOW, thumb=1)
        poser.save(frame + 1)
    return action


def rake_strongly(poser: Poser) -> object:
    """Long pulls with the whole body. The recording was too gentle for our hero, so this one is made by hand."""
    action = poser.start_action("rake")
    for frame in range(RAKE_FRAMES + 1):
        phase = frame / RAKE_FRAMES % 1
        weight, back, reach = (_at(keys, phase) for keys in (HIS_WEIGHT, HIS_BACK, HIS_REACH))
        poser.stand()
        poser.shift_hips((-0.03 + 0.02 * weight, -0.16, -0.11 + 0.22 * weight))
        poser.turn("Hips", HIS_YAW + 8 * weight, "Y")
        poser.turn("Hips", 5 + 9 * back, "X")
        for name, part in (("Spine", 0.4), ("Spine1", 0.35), ("Spine2", 0.25)):
            poser.turn(name, (18 + 18 * back) * part, "X")
            poser.turn(name, (-4 + 16 * reach) * part, "Y")
        poser.look_down(LOOKS_DOWN)
        for side, (place, out) in HIS_FEET.items():
            poser.plant_foot(side, Vector(place), 18 * weight if side == "Right" else 0, out)
        near = Vector((-0.25, 1.16, 0.13)).lerp(Vector((-0.20, 1.10, 0.44)), reach)
        way = _shaft_way(poser, near, _at(HIS_LIFT, phase) * PRONGS_UP, FORK_LENGTH + HIS_SLIDE, HIS_ASIDE)
        # The body goes back first and takes the arms with it, so the left arm is never quite straight.
        from_shoulder = near + way * HIS_HANDS - poser.place("LeftArm")
        farthest = (HIS_ARM ** 2 - from_shoulder.x ** 2 - from_shoulder.y ** 2) ** 0.5
        near.z -= max(from_shoulder.z - farthest, 0)
        poser.put_hand("Right", near, way, (-0.3, -1, -0.2), thumb=-1)
        poser.put_hand("Left", near + way * HIS_HANDS, way, (0.8, -0.6, 0), thumb=-1)
        poser.save(frame + 1)
    return action


def _shaft_way(poser: Poser, hand: Vector, lifted: float, to_prongs: float, aside: float) -> Vector:
    """Where the shaft has to point, so that the prongs are this high above the ground.

    aside: degrees to the left.
    """
    down = min((hand.y * poser.share - lifted) / to_prongs, 0.95)
    forward = (1 - down * down) ** 0.5
    return Vector((sin(radians(aside)) * forward, -down, cos(radians(aside)) * forward))


def _step(poser: Poser, feet: dict, heels: dict, side: str, keys: dict, time: float, length: float) -> None:
    """One foot makes a step forward and later comes back. The other one stays."""
    part = _at(keys, time)
    for foot, place in feet.items():
        place, heel = place.copy(), heels[foot]
        if foot == side:
            place += Vector((0, STEP_HEIGHT * 4 * part * (1 - part), length * part))
            heel *= 1 - part
        poser.plant_foot(foot, place, heel, FEET_OUT)


def _hold_upright(poser: Poser, side: str, place, turned: float, elbow: Vector, closed: float) -> None:
    """The thumb looks up. turned: 0 = the hand still hangs as usual, 1 = it is ready for something upright."""
    poser.put_hand(side, place, elbow=elbow)
    way = poser.thumb_way(side).lerp(Vector(UPRIGHT), turned)
    poser.put_hand(side, place, tuple(way), elbow, closed, thumb=1)


def pick(poser: Poser) -> object:
    """Both hands pull the vegetable out of the ground and throw it into the basket."""
    recording = Recording(RECORDED / "pick.bvh")
    start = round(PICK_TIMES[0] * FRAMES_PER_SECOND)
    follower = Follower(poser, recording, start, 370, 0, stands=True)
    follower.apply(follower.exact(start))
    sink = follower.lowest()
    follower.apply(follower.exact(start), sink)
    feet = {side: poser.place(f"{side}Foot") * FLAT for side in SIDES}
    fps = poser.scene.render.fps
    action = poser.start_action("pick")
    for frame in range(round(max(PICK_TIMES) * fps) + 1):
        time = frame / fps
        moment = follower.exact(_evenly(PICK_TIMES, time) * FRAMES_PER_SECOND)
        nearer = _at(PICK_STEP, time)
        moment.hips += Vector((0, 0, STEP_LENGTH * 0.80 * nearer))
        follower.apply(moment, sink)
        heels = {side: follower.heel(side) for side in SIDES}
        heels["Right"] += 22 * nearer
        _step(poser, feet, heels, "Left", PICK_STEP, time, STEP_LENGTH)
        share, aside, up, forward = _at(PICK_HANDS, time)
        for side, out in SIDES.items():
            own = poser.place(f"{side}Grip")
            place = own.lerp(Vector((aside * out, up, forward)), share)
            elbow = _elbow(poser, side).lerp(Vector((0.7 * out, -0.2 - place.y, -0.5)), share)
            _hold_upright(poser, side, place, share, elbow, _at(PICK_CLOSED, time))
        poser.save(frame + 1)
    return action


def take(poser: Poser, touch: tuple, staff_hand: tuple, left_hangs: tuple) -> object:
    """touch: where the shaft by the house is, staff_hand: where it is held while standing."""
    poser.stand()
    hanging = Vector(left_hangs) - poser.place("LeftArm")
    recording = Recording(RECORDED / "reach.bvh")
    start = round(TAKE_TIMES[0] * FRAMES_PER_SECOND)
    follower = Follower(poser, recording, start, 80, 0, stands=True)
    follower.apply(follower.exact(start))
    sink = follower.lowest()
    follower.apply(follower.exact(start), sink)
    feet = {side: poser.place(f"{side}Foot") * FLAT for side in SIDES}
    hands = {0: (-0.33, 0.865, 0.07), 0.5: touch, 0.62: touch, 1.12: staff_hand}
    fps = poser.scene.render.fps
    action = poser.start_action("take")
    for frame in range(round(max(STAND_UP_TIMES) * fps) + 1):
        time = frame / fps
        reaching = follower.exact(_evenly(TAKE_TIMES, time) * FRAMES_PER_SECOND)
        rising = follower.exact(_evenly(STAND_UP_TIMES, time) * FRAMES_PER_SECOND)
        moment = reaching.mixed(rising, _at({0.5: 0, 0.68: 1}, time))
        moment.hips += Vector((0, 0, 0.12 * _at(TAKE_STEP, time)))
        follower.apply(moment, sink)
        heels = {side: follower.heel(side) for side in SIDES}
        heels["Left"] += 14 * _at(TAKE_STEP, time)
        _step(poser, feet, heels, "Right", TAKE_STEP, time, 0.24)
        poser.put_hand("Left", poser.place("LeftArm") + hanging, elbow=(0.3, 0, -1))  # it just hangs
        closed = _at({0: 0, 0.4: 0.3, 0.55: 1, 1.12: 1}, time)
        turned = _at({0: 0, 0.42: 1}, time)
        _hold_upright(poser, "Right", _at(hands, time), turned, Vector((-0.5, -0.6, -0.6)), closed)
        poser.save(frame + 1)
    return action

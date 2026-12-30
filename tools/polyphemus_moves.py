"""How Polyphemus rolls the stone that closes his cave, and how he fights: he takes the club from the pillar, stands
and walks with it, strikes the ground, sweeps around himself, throws rocks, listens when smoke
has blinded him, and, beaten, sits down.

Used by convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from math import cos, pi, radians, sin

from hero_moves import REST, stand_like_recorded
from hero_poses import Poser, update
from mathutils import Vector

CLUB_HAND = (-0.47, 0.86, 0.13)
CLUB_WAY = (-0.16, -0.62, 0.77)  # from the hand to the thick end
FREE_HAND = (0.47, 0.87, 0.12)

# He faces the stone. It rolls from his left to his right: he pushes, and then reaches back for the next push.
STANCE = dict(left_foot=(0.17, 0, 0.10), right_foot=(-0.19, 0, -0.12), left_out=14, right_out=16)
REACHES = dict(STANCE, hips=(0.10, -0.10, 0.03), twist=16, lean=13, nod=6, left=(0.47, 1.17, 0.47), right=(0.03, 1.02, 0.52))
PUSHES = dict(STANCE, hips=(0.02, -0.15, 0.07), twist=4, lean=18, nod=10, left=(0.27, 1.13, 0.52), right=(-0.17, 1.02, 0.54))
PUSHED = dict(STANCE, hips=(-0.12, -0.11, 0.06), twist=-14, lean=16, nod=8, left=(0.03, 1.14, 0.52), right=(-0.42, 1.06, 0.45))
LETS_GO = dict(STANCE, hips=(-0.02, -0.08, 0.02), twist=2, lean=11, nod=5, left=(0.27, 1.12, 0.37), right=(-0.19, 1.00, 0.38))
ROLL_KEYS = {1: REACHES, 15: PUSHES, 31: PUSHED, 39: LETS_GO, 47: REACHES}  # see PUSH in client/scenes/homecoming.py


# --- The fight. All of it is played at its own speed, 24 frames a second ---
# aim = where the club points, from the hand to its thick end. closed: 1 = the left hand holds the club too.
HANGS = dict(REST, left_foot=(0.03, 0, 0.03), right_foot=(-0.03, 0, -0.03), right=CLUB_HAND, aim=CLUB_WAY, left=FREE_HAND, closed=0)

# The club leans on the pillar in front of him. See show_club in client/world/cave.py: that is where it is then.
LEANING_HAND, LEANING_WAY = (-0.199, 0.816, 0.506), (-0.278, -0.816, -0.506)
REACHES_FOR = dict(HANGS, hips=(0, -0.05, 0.07), lean=21, nod=14, left_foot=(0.04, 0, 0.12), right=LEANING_HAND, aim=LEANING_WAY)
LIFTS = dict(HANGS, hips=(0, -0.02, 0), lean=2, nod=4, right=(-0.44, 1.06, 0.34), aim=(-0.42, -0.88, 0.10))
WEIGHS = dict(HANGS, lean=-3, nod=12, right=(-0.38, 1.12, 0.40), aim=(-0.10, 0.42, 0.90))
TAKE_KEYS = {1: dict(HANGS, aim=LEANING_WAY), 13: REACHES_FOR, 17: REACHES_FOR, 27: LIFTS, 37: WEIGHS, 43: WEIGHS, 55: HANGS}  # see CLUB_TAKEN in shared/homecoming.py

# With both hands high over the head, and down with the weight of the whole body.
POUND_LIFT = dict(HANGS, hips=(0, -0.06, 0), lean=5, right=(-0.10, 1.22, 0.42), aim=(0, 0.75, 0.66), closed=1)
POUND_HIGH = dict(
    HANGS, hips=(0, -0.02, -0.09), lean=-19, nod=-12, left_foot=(0.06, 0, 0.14), right_foot=(-0.07, 0, -0.12),
    right=(-0.06, 1.84, -0.04), aim=(0.0, 0.62, -0.78), closed=1,
)
POUND_DOWN = dict(
    HANGS, hips=(0, -0.28, 0.10), lean=58, nod=-10, left_foot=(0.10, 0, 0.36), right_foot=(-0.10, 0, -0.22), right_heel=26,
    right=(-0.05, 0.66, 0.60), aim=(0, -0.55, 0.835), closed=1,
)
POUND_KEYS = {1: HANGS, 9: POUND_LIFT, 18: POUND_HIGH, 26: dict(POUND_HIGH, lean=-22), 32: POUND_DOWN, 43: POUND_DOWN, 60: HANGS}

# Around himself from the right to the left, a little lower than the head of a man. See SWEEP_KEYS in hero_skills.py.
AROUND_GUARD = dict(
    hips=(0, -0.08, 0), yaw=-14, lean=6, twist=-10, nod=8, left_foot=(0.05, 0, 0.16), right_foot=(-0.07, 0, -0.14),
    left_heel=0, right_heel=0, left_out=4, right_out=24, heading=-30, rise=-30, out=0.42, at=-38, down=0.42, apart=0.12,
)
AROUND_READY = dict(
    AROUND_GUARD, hips=(-0.05, -0.13, -0.06), yaw=-40, lean=5, twist=-44, nod=4, heading=-140, rise=-4, out=0.40, at=-78, down=0.24,
)
AROUND_PAST = dict(
    AROUND_GUARD, hips=(0.05, -0.18, 0.10), yaw=22, lean=17, twist=46, nod=10, left_foot=(0.07, 0, 0.32), right_heel=36, right_out=12,
    heading=118, rise=-14, out=0.42, at=62, down=0.30,
)
AROUND_KEYS = {
    1: AROUND_GUARD, 16: AROUND_READY, 25: dict(AROUND_READY, heading=-148, twist=-47), 31: dict(AROUND_GUARD, twist=0, yaw=-8, heading=-12, at=-8, rise=-24, lean=16, down=0.40, out=0.46, hips=(0, -0.18, 0.05)),
    37: AROUND_PAST, 43: dict(AROUND_PAST, heading=126), 60: AROUND_GUARD,
}

# He lifts a rock with his left hand, carries it to the shoulder and throws it far; the club stays in the right one.
# palm: where the left palm looks; the rock lies on it. thumb: where its thumb points.
# See ROCK_TAKEN, AIMS_AT and THROW in shared/polyphemus.py: frames 18, 30 and 48.
EMPTY = dict(
    HANGS, hips=(0, 0, 0), lean=0, twist=0, nod=0, yaw=0, left_out=6, right_out=6, left_heel=0, right_heel=0,
    palm=(-1, 0, 0.1), thumb=(0, 0, 1), closed=0.45,
)
STOOPS = dict(
    EMPTY, hips=(0.03, -0.42, -0.08), lean=58, twist=-10, nod=-14, left_foot=(0.12, 0, 0.06), right_foot=(-0.12, 0, -0.10), left_out=20, right_out=18, right_heel=22,
    left=(0.42, 0.39, 0.44), palm=(-0.92, 0.38, 0), thumb=(0.55, 0.65, 0.4), right=(-0.46, 0.63, 0.06), aim=(-0.50, 0.10, 0.85), closed=0.25,
)
SHOULDERS = dict(
    STOOPS, hips=(0, -0.08, -0.02), lean=-2, twist=12, nod=2, right_heel=0, left_foot=(0.10, 0, -0.08), right_foot=(-0.09, 0, 0.14),
    left=(0.44, 1.26, 0.10), palm=(-0.10, 1, 0.05), thumb=(-0.6, 0, -0.7), right=(-0.46, 0.98, 0.26), aim=(-0.20, 0.35, 0.90),
)
WINDS_UP = dict(
    SHOULDERS, hips=(0.03, -0.12, -0.12), lean=-15, twist=36, nod=4, yaw=16, left_foot=(0.12, 0, -0.16), right_foot=(-0.09, 0, 0.24),
    left=(0.50, 1.36, -0.24), palm=(-0.05, 0.92, 0.38), right=(-0.30, 1.16, 0.44), aim=(-0.20, 0.62, 0.75),
)
THROWS = dict(
    SHOULDERS, hips=(-0.02, -0.10, 0.12), lean=20, twist=-26, nod=-4, yaw=-8, left_foot=(0.12, 0, -0.16), right_foot=(-0.09, 0, 0.28), left_heel=30,
    left=(0.14, 1.58, 0.66), palm=(0, 0.40, 0.92), right=(-0.54, 0.98, -0.02), aim=(-0.40, 0.10, 0.90),
)
FOLLOWS = dict(
    THROWS, hips=(-0.02, -0.16, 0.18), lean=36, twist=-40, nod=-12, left_heel=40, left=(-0.04, 0.98, 0.78), palm=(-0.2, -0.75, 0.6), thumb=(-0.7, 0.2, 0.3),
)
THROW_KEYS = {1: EMPTY, 14: STOOPS, 18: STOOPS, 30: SHOULDERS, 40: WINDS_UP, 43: WINDS_UP, 48: THROWS, 54: FOLLOWS, 70: EMPTY}

# Smoke stings his eye: he staggers back, rubs it with the left hand and coughs. Later he only listens.
# at: how far the face is turned to his left, degrees. closed: 1 = the hand is on the eye or behind the ear.
BLINDED = dict(HANGS, left_out=6, right_out=6, at=0)
STUNG = dict(BLINDED, hips=(0, -0.05, -0.12), lean=-10, nod=-14, left_foot=(0.06, 0, 0.10), right_foot=(-0.08, 0, -0.22), at=-14, right=(-0.52, 0.92, 0.02), closed=0.9)
RUBS = dict(BLINDED, hips=(0.02, -0.13, -0.06), lean=24, nod=30, left_foot=(0.10, 0, 0.12), right_foot=(-0.12, 0, -0.18), at=10, right=(-0.46, 0.76, 0.16), closed=1)
SHAKES = dict(RUBS, lean=30, at=-16)
EYE_KEYS = {1: BLINDED, 9: STUNG, 17: STUNG, 27: RUBS, 34: SHAKES, 41: RUBS, 48: SHAKES, 56: dict(RUBS, lean=14, nod=8), 70: BLINDED}
LISTENS = dict(
    BLINDED, hips=(0.03, -0.12, 0.02), lean=17, twist=8, nod=8, left_foot=(0.09, 0, 0.16), right_foot=(-0.10, 0, -0.14), left_out=14, right_out=16,
    at=-34, right=(-0.47, 0.80, 0.14), closed=1,
)
LISTENS_LEFT = dict(LISTENS, hips=(-0.03, -0.13, 0.02), twist=-14, lean=19, at=30)
LISTEN_KEYS = {1: LISTENS, 34: dict(LISTENS, lean=18.5, at=-30), 58: LISTENS_LEFT, 94: dict(LISTENS_LEFT, lean=20.5, at=34), 121: LISTENS}
EYE, EAR = (0.0, 0.10, 0.125), (0.125, 0.075, 0.035)  # from the joint of the head to the palm there

# Beaten, he lets the club go and sits down on the ground. Later he gets up the same way. closed: 1 = the arms rest on the knees.
STAGGERS = dict(HANGS, hips=(0.02, -0.10, -0.05), lean=22, nod=26, right=(-0.44, 0.86, 0.18), left=(0.20, 1.02, 0.30), left_foot=(0.08, 0, 0.10), right_foot=(-0.08, 0, -0.06))
SINKS = dict(
    STAGGERS, hips=(0, -0.46, -0.20), lean=40, nod=24, left_foot=(0.10, 0, 0.16), right_foot=(-0.12, 0, 0.10),
    right=(-0.42, 0.52, 0.10), left=(0.44, 0.50, 0.12), left_out=14, right_out=16,
)
SITS = dict(
    SINKS, hips=(0, -0.79, -0.34), lean=30, nod=32, left_foot=(0.12, 0, 0.12), right_foot=(-0.15, 0, 0.05),
    left_out=16, right_out=20, closed=1,
)
SIT_KEYS = {1: HANGS, 14: STAGGERS, 32: SINKS, 48: SITS}


def _level(heading: float, rise: float) -> Vector:
    heading, rise = radians(heading), radians(rise)
    return Vector((sin(heading) * cos(rise), sin(rise), cos(heading) * cos(rise)))


def make_giant_moves(poser: Poser, walk) -> dict[str, object]:
    """walk: the finished walk; with the club only the right arm is different."""

    def rest(_phase):
        poser.put_hand("Right", CLUB_HAND, CLUB_WAY, elbow=(-1, -0.4, -0.3))
        poser.put_hand("Left", FREE_HAND, elbow=(1, -0.4, -0.3))

    def press(hands):
        """Both palms lie flat on the stone, the fingers point up."""
        for side, out in (("Left", 1), ("Right", -1)):
            poser.put_hand(
                side, hands[side.lower()], stick=(-out, 0.25, 0), elbow=(0.9 * out, -0.6, -0.2), closed=0.0, thumb=1,
                palm_way=(0, 0, 1), patient=True,
            )

    def hold_club(hands):
        way, right = Vector(hands["aim"]).normalized(), Vector(hands["right"])
        poser.put_hand("Right", hands["right"], tuple(way), elbow=(-1, -0.4, -0.3), thumb=0)
        place = tuple(Vector(hands["left"]).lerp(right - way * 0.095, hands["closed"]))
        poser.put_hand("Left", place, elbow=(1, -0.4, -0.3))
        if hands["closed"] > 0:
            stick = poser.thumb_way("Left").lerp(way, hands["closed"])
            poser.put_hand("Left", place, tuple(stick), elbow=(1, 0.0, 0.0), closed=hands["closed"], thumb=1)

    def throw(hands):
        poser.put_hand("Right", hands["right"], tuple(Vector(hands["aim"]).normalized()), elbow=(-1, -0.4, -0.3), thumb=0)
        palm = Vector(hands["palm"]).normalized()
        thumb = Vector(hands["thumb"])
        poser.put_hand(
            "Left", hands["left"], tuple((thumb - palm * thumb.dot(palm)).normalized()), elbow=(1, -0.7, -0.3), closed=hands["closed"], thumb=1,
            palm_way=tuple(palm), patient=True,
        )

    def touch(spot, palm, thumb):
        """The left hand is on the face or beside it, wherever that is turned. All three are seen from the face."""
        def hold(hands):
            poser.turn("Head", hands["at"], "Y")
            face = poser.bone("Head").matrix.to_3x3() @ poser.standing_turns["Head"].transposed()
            poser.put_hand("Right", hands["right"], CLUB_WAY, elbow=(-1, -0.4, -0.3), thumb=0)
            place = Vector(hands["left"]).lerp(poser.place("Head") + face @ Vector(spot), hands["closed"])
            poser.put_hand(
                "Left", tuple(place), tuple(face @ Vector(thumb)), elbow=(1, -0.6, 0.2), closed=0.25, thumb=1, palm_way=tuple(face @ Vector(palm)), patient=True,
            )
        return hold

    def swing_around(hands):
        middle = (poser.place("LeftArm") + poser.place("RightArm")) / 2
        middle += _level(hands["at"], 0) * hands["out"] - Vector((0, hands["down"], 0))
        way = _level(hands["heading"], hands["rise"])
        for side, sign in (("Right", 1), ("Left", -1)):
            poser.put_hand(
                side, middle + way * hands["apart"] * sign / 2, tuple(way), elbow=(-0.7 * sign, -0.6, -0.3), thumb=1, patient=True,
            )

    def sit(hands):
        for side, out in (("Right", -1), ("Left", 1)):
            on_knee = poser.place(f"{side}Leg") + Vector((-0.02 * out, 0.09, 0.10))
            place = Vector(hands[side.lower()]).lerp(on_knee, hands["closed"])
            poser.put_hand(side, tuple(place), elbow=(out, -0.4, -0.3))

    def walk_with_club(name="walk_club", is_blind=False):
        first, last = (int(frame) for frame in walk.frame_range)
        poser.armature.animation_data.action = walk
        poses = []
        for frame in range(first, last + 1):
            poser.scene.frame_set(frame)
            poses.append({b.name: b.matrix_basis.copy() for b in poser.bones})
        action = poser.start_action(name)
        for i, pose in enumerate(poses):
            for b in poser.bones:
                b.matrix_basis = pose[b.name]
            if is_blind:
                update()  # the bones must first be where this frame has them
                poser.turn("Spine", 13, "X")
                poser.turn("Head", 16 * sin(2 * pi * i / (last - first)), "Y")
            swing = poser.place("LeftFoot").z - poser.place("RightFoot").z  # the arm goes together with the other leg
            hand = poser.place("RightArm") + Vector((-0.17, -0.56, 0.06 + 0.16 * swing))
            poser.put_hand("Right", hand, (-0.16, -0.62 + 0.10 * swing, 0.77), elbow=(-1, -0.4, -0.3))
            if is_blind:  # he feels the way before him
                aside = 0.13 * sin(2 * pi * i / (last - first))
                poser.put_hand(
                    "Left", poser.place("LeftArm") + Vector((-0.06 + aside, -0.10, 0.46)), (-1, 0.1, 0.1), elbow=(0.8, -0.8, 0),
                    closed=0.1, thumb=1, palm_way=(0, -0.45, 0.89), patient=True,
                )
            poser.save(first + i)
        return action

    return {
        "walk_club": walk_with_club(),
        "walk_blind": walk_with_club("walk_blind", is_blind=True),
        "rub_eye": poser.make("rub_eye", EYE_KEYS, touch(EYE, palm=(0, 0, -1), thumb=(0, 1, 0))),
        "idle_listen": poser.make("idle_listen", LISTEN_KEYS, touch(EAR, palm=(-0.35, 0, 0.94), thumb=(-0.94, 0.1, -0.35))),
        "take_club": poser.make("take_club", TAKE_KEYS, hold_club),
        "pound": poser.make("pound", POUND_KEYS, hold_club),
        "throw": poser.make("throw", THROW_KEYS, throw),
        "sweep_around": poser.make("sweep_around", AROUND_KEYS, swing_around),
        "sit_down": poser.make("sit_down", SIT_KEYS, sit),
        "idle_giant": stand_like_recorded(poser, "idle_giant", rest),
        "roll": poser.make("roll", ROLL_KEYS, press),
    }

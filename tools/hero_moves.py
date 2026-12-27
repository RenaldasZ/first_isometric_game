"""What the hero and the heroine can do: stand, run, pull out vegetables, take the pitchfork,
rake hay, blow into the seashell, lift a heavy stone, fight and fall.

Used by convert_hero.py and convert_heroine.py inside Blender. See hero_poses.py for what the numbers mean.
"""
from collections.abc import Callable
from math import cos, pi
from pathlib import Path

import hero_work
from hero_death import die
from follow_recording import Follower
from hero_poses import Poser, update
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

GUARD = {
    "hips": (0, -0.06, 0), "yaw": -38, "lean": 4, "twist": 0, "nod": 4,
    "left_foot": (0, 0, 0.20), "right_foot": (-0.04, 0, -0.24), "left_heel": 0, "right_heel": 14,
    "left_out": 0, "right_out": 38,  # the hips are turned to the right, and the back leg with them
    "right": (-0.22, 1.00, 0.00), "left": (-0.10, 1.07, 0.42),
}
STAB_READY = dict(GUARD, hips=(0, -0.08, -0.09), lean=0, right=(-0.25, 1.02, -0.14), left=(-0.12, 1.09, 0.28))
STAB_HIT = dict(
    GUARD, hips=(0, -0.14, 0.16), yaw=-22, lean=14, left_foot=(0, 0, 0.42), right_heel=34,
    right=(-0.16, 1.06, 0.30), left=(-0.07, 1.10, 0.69),
)

# The shaft of the pitchfork that leans on the house.
TOUCH = (-0.13, 1.00, 0.59)

# Blowing into the seashell: take it from the stone, blow, and put it back.
LIPS = Vector((0, 0.075, 0.135))  # from the lower end of the head bone
FROM_LIPS = Vector((0.075, -0.035, 0.175))  # to the hand that holds the shell
WITH_SHELL = dict(REST, left=(0.10, 0.98, 0.66), closed=0, at_lips=0)
del WITH_SHELL["right"]
REACH_SHELL = dict(WITH_SHELL, hips=(0, -0.07, 0.15), lean=27, nod=18, left_foot=(0, 0, 0.30), right_heel=18)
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
    poser: Poser, walk_start: int, rake: Callable[[Poser], object], feet_closer: float = 0.0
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

    def hold_spear(hands):
        """Both thumbs point at the prongs."""
        way = Vector(hands["left"]) - Vector(hands["right"])
        poser.put_hand("Right", hands["right"], tuple(way), elbow=(-0.7, 0.1, -0.8), thumb=1)
        poser.put_hand("Left", hands["left"], tuple(way), elbow=(0.5, -0.9, 0), thumb=1)

    def hold_shell(hands):
        """The thumb points at the lips, as when someone drinks from a bottle. The other hand has the pitchfork."""
        hold_staff()
        lips = poser.place("Head") + LIPS * poser.share
        place = Vector(hands["left"]).lerp(lips + FROM_LIPS * poser.share, hands["at_lips"])
        elbow = (0.9, -0.6, 0.1)
        poser.put_hand("Left", place, elbow=elbow)
        way = poser.thumb_way("Left").lerp((lips - place).normalized(), min(hands["closed"] / 0.6, 1))
        poser.put_hand("Left", place, tuple(way), elbow, hands["closed"], thumb=1)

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

    # What does not belong to the body stands in the same place for everyone, whatever their size.
    touch = tuple(value / poser.share for value in TOUCH)
    fixed = {
        AT_FORK, GIFT_PLACE, *UNDER_STONE.values(), *UP_STONE.values(), *HIGH_STONE.values(), *OVER_STONE.values(),
    }

    def for_this_size(keys):
        return {
            frame: {k: tuple(v / poser.share for v in value) if value in fixed else value for k, value in key.items()}
            for frame, key in keys.items()
        }

    return {
        "idle": stand_like_recorded(poser, "idle", lambda phase: None),
        "idle_armed": stand_like_recorded(poser, "idle_armed", lambda phase: hold_staff()),
        "run": run_like_recorded(poser, "run", lambda phase: None),  # players are too fast for a walk
        "run_armed": run_like_recorded(poser, "run_armed", carry),
        "rake": rake(poser),
        "stab": poser.make("stab", {1: GUARD, 5: STAB_READY, 9: STAB_HIT, 12: STAB_HIT, 20: GUARD}, hold_spear),
        "take": hero_work.take(poser, touch, STAFF_HAND, LEFT_HANGS),
        "pick": hero_work.pick(poser),
        "blow": poser.make("blow", SHELL_KEYS, hold_shell),
        "heave": poser.make("heave", for_this_size(STONE_KEYS), hold_stone),
        "lift": poser.make("lift", for_this_size(LIFT_KEYS), lift_stone),
        "die": die(poser),
    }

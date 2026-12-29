"""What the big wave does with the body of the player, and how they get up on the shore after it.

The movement that takes the weapon from the ground, played backward, also puts it there.
"""
from math import sin, sqrt

from panda3d.core import LQuaternionf
from ursina import Vec3, clamp, scene, time

from client.world.bodies import loop, show_moment
from client.world.cleanup import set_enabled

# --- In the water ---
FALLS_IN = 0.55  # seconds until the wave has laid the body down
WEAPON_LOST_AT = 0.2  # seconds: the foam hides it
ROLLS_FOR = 2.0  # seconds in which the water turns the body over
SPINS = 28  # degrees per second
HIPS = 0.95  # tiles from the feet; the body turns around them
LIES_AT = 0.36  # tiles from the bottom of the water that holds the body, see FLOATS_AT in client/scenes/flood.py

# --- On the shore, in seconds after the eyes opened ---
LIES_FOR, KNEELS_IN = 2.6, 2.3
KNEELS = 0.50  # which part of the fall looks like kneeling; it is played backward
REACHES_AT = LIES_FOR + KNEELS_IN - 0.15
GRAB_STARTS = 0.40  # seconds into the "grab" movement: from the knees there is no need for its beginning
GRAB_TAKES, GRAB_ENDS = 25 / 30, 57 / 30  # seconds into it; see GRAB_KEYS in tools/hero_moves.py
TAKEN = REACHES_AT + GRAB_TAKES - GRAB_STARTS
STANDS_FROM = 1.25  # seconds into it: from here it slowly changes into usual standing
RISING_SPEED = 0.7  # of the movement, after the weapon is taken
WAKES_UP_IN = TAKEN + (GRAB_ENDS - GRAB_TAKES) / RISING_SPEED
ON_SAND = 0.03  # tiles
HAND_CLOSES_IN = 0.15  # seconds
BENDS_FROM = 0.4  # seconds of the "grab" movement in which it takes over from standing with empty hands
LAYS_AT = 0.8  # how quickly the weapon is laid down and taken again


class Castaway:
    def __init__(self, character) -> None:
        self.character = character
        self.drift = Vec3(0, 0, 0)  # how far the water has carried the body
        self.swept_for: float | None = None  # seconds in the water; None = not there
        self.wake_time: float | None = None  # seconds since the eyes opened; None = awake
        self.lying = 0.0  # which part of the fall is seen; 1 = lies on the ground
        self.laying: float | None = None  # the moment of "grab" while the weapon is put down: 0 = it lies there; None = in the hands
        self._is_floating = False
        self._grips: tuple | None = None  # where each hand takes a weapon from the ground, and its direction

    @property
    def is_helpless(self) -> bool:
        return self.swept_for is not None or self.wake_time is not None

    @property
    def has_weapon(self) -> bool:
        """Is it in the hands?"""
        return self.swept_for is None and (self._grab_time is None or self._grab_time >= GRAB_TAKES)

    @property
    def _grab_time(self) -> float | None:
        """The moment of the "grab" movement."""
        if self.wake_time is None:
            return self.laying
        since = self.wake_time - TAKEN
        return GRAB_TAKES + since * (RISING_SPEED if since > 0 else 1)

    @property
    def grab_amount(self) -> float:
        if self._grab_time is None:
            return 0.0
        begins = gently(self._grab_time / BENDS_FROM) if self.wake_time is None else gently((self._grab_time - GRAB_STARTS) / 0.45)
        return begins * (1 - self._standing)

    @property
    def _standing(self) -> float:
        """How much of the usual way to stand is already seen."""
        return gently((self._grab_time - STANDS_FROM) / (GRAB_ENDS - STANDS_FROM))

    @property
    def swept_amount(self) -> float:
        return 0.0 if self.swept_for is None else gently(self.swept_for / 0.3)

    def lay_weapon(self, is_wanted: bool) -> None:
        """Call it in every frame. is_wanted: put it on the ground; otherwise take it again."""
        if self.laying is None:
            if not is_wanted:
                return
            self.laying = GRAB_ENDS
        self.laying = max(self.laying + (-1 if is_wanted else 1) * LAYS_AT * time.dt, 0)
        if self.laying > GRAB_ENDS:
            self.laying = None

    def rescue(self) -> None:
        """Nothing has happened: the usual body again."""
        self.drift = Vec3(0, 0, 0)
        self.swept_for = self.wake_time = self.laying = None
        self._is_floating = False
        self.lying = 0.0
        self.character.figure.position = Vec3(0, 0, 0)
        self.character.figure.rotation = Vec3(0, 0, 0)

    def move(self) -> None:
        """Choose the moment of every movement. Call it before they are blended."""
        body = self.character.body
        if self.swept_for is not None and not self._is_floating:
            self._is_floating = True
            loop(body, "swept")
        if self._grab_time is None:
            return
        if self.wake_time is not None and self.wake_time >= WAKES_UP_IN:
            self.rescue()
            return
        if not self._grips:
            self._learn_grips()
        if self.wake_time is None:
            show_moment(body, "grab", self.laying)
            return
        self.lying = 1 - (1 - KNEELS) * gently((self.wake_time - LIES_FOR) / KNEELS_IN)
        if self.grab_amount > 0:
            show_moment(body, "grab", self._grab_time)
        if self._grab_time > GRAB_TAKES:
            self.lying = 0.0

    def float(self) -> None:
        """Lay the body down, turn it over and let the water play with it."""
        if self.swept_for is None:
            return
        figure, seconds = self.character.figure, self.swept_for
        away = Vec3(1, 0, -1)  # where the wave goes
        ahead = Vec3(*scene.getRelativeVector(self.character, (0, 0, 1)))
        falls_forward = away.dot(ahead) > 0
        fell = gently(seconds / FALLS_IN)
        # In the end the face looks up.
        roll = (180 if falls_forward else 360) * gently(seconds / ROLLS_FOR) + 16 * sin(seconds * 2.1) * fell
        turn = _turn(roll, (0, 1, 0)) * _turn((84 + 7 * sin(seconds * 2.6)) * fell * (1 if falls_forward else -1), (1, 0, 0))
        turn *= _turn(SPINS * seconds, (0, 1, 0))
        figure.setQuat(turn)
        height = HIPS + (LIES_AT + 0.05 * sin(seconds * 3.1) - HIPS) * fell
        figure.setPos(Vec3(0, height, 0) - Vec3(*turn.xform((0, HIPS, 0))))

    def hold_weapon(self) -> None:
        """Until the hand takes it, the weapon lies on the sand. Then it rises together with the hand."""
        character = self.character
        if self.swept_for is not None:
            set_enabled(character.weapon, self.swept_for < WEAPON_LOST_AT)
        if self._grab_time is None or not self._grips:
            return
        taken = self._grab_time >= GRAB_TAKES
        closing = gently((self._grab_time - GRAB_TAKES + HAND_CLOSES_IN) / HAND_CLOSES_IN)
        grips = [
            (Vec3(place.x, ON_SAND + (place.y - ON_SAND) * closing, place.z), turn) for place, turn in self._grips
        ]
        if character.look.has_two:
            if taken:
                return  # the swords belong to the hands, see swords.py
            character.weapon.let_go()
            for sword, (place, turn) in zip(character.weapon.pair, grips):
                sword.setPos(character.figure, place)
                sword.setQuat(character.figure, turn)
        elif character.look.has_blades:
            character.lay_axe(None if taken else (grips[0][0], _way(grips[0][1])), self._standing)
        else:
            character.raise_shaft(None if taken else grips[0][0], _way(self._grips[0][1]), self._standing)

    def _learn_grips(self) -> None:
        """Look where the hands will be at the moment when they take the weapon."""
        character = self.character
        body = character.body
        for animation in body.getAnimNames():
            body.setControlEffect(animation, 0.0)
        body.setControlEffect("grab", 1.0)
        show_moment(body, "grab", GRAB_TAKES)
        self._grips = tuple(
            (Vec3(*hand.getPos(character.figure)), hand.getQuat(character.figure))
            for hand in (character.hand, character.other_hand)
        )


def shaft_way(height: float, length: float, ahead: Vec3) -> Vec3:
    """Where a shaft points when a hand lifts it to this height, while its lower end stays on the ground.

    length: from the hand to the lower end.
    """
    up = clamp(height / length, 0, 1)
    flat = Vec3(ahead.x, 0, ahead.z).normalized()
    return flat * sqrt(1 - up * up) + Vec3(0, up, 0)


def gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)


def _turn(angle: float, axis: tuple[float, float, float]) -> LQuaternionf:
    turn = LQuaternionf()
    turn.setFromAxisAngle(angle, axis)
    return turn


def _way(turn: LQuaternionf) -> Vec3:
    return Vec3(*turn.xform((0, 1, 0))).normalized()

"""The wave at the end of the island's story. Only the player whose story has reached it sees it.

In the night everything goes silent and the sea draws back. Then a wave comes out of the dark, runs over the land
almost to the campfire, and stops. A voice speaks from it, and a second, bigger wave carries the player away.

If somebody attacks the player before that, the water goes away, and everything begins again later.
"""
import random
import time as clock
from math import sqrt

from ursina import Vec3, clamp, time

from client.core.state import GameState
from client.core.unit import Unit
from client.story.conversations import SEA_SPEAKS
from client.ui.conversation_window import ConversationWindow
from client.world.cleanup import destroy_all
from client.world.effects import SPRAY, CameraShake, Flying
from client.world.sea import CALM, Sea, Tide, curve
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.world import GRID_HEIGHT, GRID_WIDTH

PEACE = 18.0  # seconds of the usual night before it begins
# When each part begins, in seconds after that.
EBB_AT, WAVE_AT, STOPS_AT, SPEAKS_AT = 4.0, 14.0, 26.0, 27.5
HUSH_TIME = 3.0  # seconds in which the night goes silent
EBB_TIME = 8.0
LEAVING_TIME = 13.0  # of the water, after the voice
LOOKS_BACK_AFTER = 5.0  # seconds of that, and the camera returns to the player

EBB = 0.5  # tiles
WAVE_STARTS, FIRST_LAND, WAVE_STOPS = -16.0, 0.0, 24.0  # tiles from the far corner of the map
SEA_SPEED = 5.7  # tiles per second beside the island, where nothing slows it down
RING_STOPS = 3.5  # tiles inland from the other shores
CREST = 2.3  # tiles
SECOND_STARTS, SECOND_SPEED = -8.0, 9.0  # the second wave: tiles from the far corner, tiles per second
SECOND_CREST, SECOND_SWELL = 3.0, 1.9
COMES_CLOSER_IN = 3.0  # seconds, the camera
DRIFT_SPEED = 3.2  # tiles per second, of the player in the water
DARK_AFTER = 1.7  # seconds after the wave has reached the player
SHAKE = 0.05  # tiles
SPRAY_EVERY = 0.07  # seconds
COVERS_AFTER = 0.3  # tiles behind the front the water is deeper than a person
FLOATS_AT = 0.45  # tiles from the feet of someone who floats up to the water
DEAF_TIME = 0.7  # the player may still hold a key


class Flood:
    def __init__(self, sea: Sea, shake: CameraShake) -> None:
        self.sea = sea
        self.shake = shake
        self.window: ConversationWindow | None = None
        self.hush = 0.0  # 1 = everything on the island is silent
        self._quiet_time = 0.0
        self._age: float | None = None  # seconds since it began
        self._leaving: float | None = None  # seconds since the water began to go away
        self._second: float | None = None  # seconds since the second wave rose
        self._reached_at: float | None = None  # the same clock: when it took the player
        self._has_spoken = False
        self._is_disturbed = False
        self._opened_at = 0.0
        self._next_spray = 0.0
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    @property
    def is_undisturbed(self) -> bool:
        """It goes on, and nobody attacks the player."""
        return self._age is not None and not self._is_disturbed

    @property
    def is_watched(self) -> bool:
        """The camera shows the sea."""
        return self.is_undisturbed and self._age >= EBB_AT and (self._leaving is None or self._leaving < LOOKS_BACK_AFTER)

    def refresh(self, state: GameState, is_dark: bool, is_busy: bool) -> None:
        """is_dark: the night has fully come. is_busy: another conversation is open."""
        player = state.player
        if self._age is None:
            is_calm = is_dark and not is_busy and not state.foe and player and player.is_alive
            self._quiet_time = self._quiet_time + time.dt if is_calm else 0.0
            if self._quiet_time < PEACE:
                return
            self._age, self._is_disturbed, self._has_spoken = 0.0, False, False
        hp = player.hp if player else 0
        if self._second is None and (hp < self._player_hp or state.foe):
            self._is_disturbed = True  # somebody attacks: the player has to see that
            self.stop_talking()
        self._player_hp = hp

        before, self._age = self._age, self._age + time.dt
        if before < WAVE_AT <= self._age:
            sounds.play("flood")
        if self._age >= SPEAKS_AT and not self.is_talking:
            if self._is_disturbed:
                self._leaving = (self._leaving or 0.0) + time.dt
            elif self._has_spoken:
                self._send_second_wave(player)
            elif not is_busy and player and player.is_alive:
                sounds.play("sea_voice")
                self.window = ConversationWindow(SEA_SPEAKS, player.profile.name, self.stop_talking)
                self._opened_at, self._has_spoken = clock.monotonic(), True
        if self._leaving and self._leaving >= LEAVING_TIME:
            self.stop()
            return
        self.hush = clamp(self._age / HUSH_TIME, 0, 1) * (1 - (self._leaving or 0) / LEAVING_TIME)
        self.sea.show(tide_at(self._age, self._leaving or 0.0, self._second))
        self._shake_and_splash()

    def _send_second_wave(self, player: Unit | None) -> None:
        if self._second is None:
            self._second = 0.0
            sounds.play("flood", pitch=0.9)
        self._second += time.dt
        if self._reached_at is None and player:
            place = to_3d(*player.position)
            if self.sea.tide.second_front > (place.x - place.z) / sqrt(2):
                self._reached_at = self._second

    @property
    def is_carrying(self) -> bool:
        """The second wave comes, and the player can do nothing any more."""
        return self._second is not None

    @property
    def closer(self) -> float:
        """How near to the player the camera already is while the second wave comes, from 0 to 1."""
        return _gently((self._second or 0.0) / COMES_CLOSER_IN)

    @property
    def carried_for(self) -> float:
        """Seconds since the water took the player."""
        return 0.0 if self._reached_at is None else self._second - self._reached_at

    def has_covered(self, place: Vec3) -> bool:
        """Is this place already behind the second wave? Nobody but the player is seen there any more."""
        return self._second is not None and self.sea.tide.second_front - COVERS_AFTER > (place.x - place.z) / sqrt(2)

    @property
    def is_over(self) -> bool:
        """Time for the darkness."""
        return self.carried_for > DARK_AFTER

    def drifted(self, player: Unit) -> Vec3:
        """How far the water has already carried the player, and how high it holds them."""
        way = Vec3(1, 0, -1).normalized() * DRIFT_SPEED * self.carried_for
        place = to_3d(*player.position) + way
        return way + Vec3(0, max(self.sea.height_at(place.x, place.z) - FLOATS_AT, 0), 0)

    def _shake_and_splash(self) -> None:
        if self._second is None:
            front, power = self.sea.tide.front, (WAVE_STOPS - self.sea.tide.front) / (WAVE_STOPS - FIRST_LAND)
            if not (WAVE_AT < self._age < STOPS_AT and front > FIRST_LAND):
                return
        else:
            front, power = self.sea.tide.second_front, 1.2
        self.shake.add(SHAKE * power)
        self._next_spray -= time.dt
        if self._next_spray <= 0:
            self._next_spray = SPRAY_EVERY / max(power, 0.2)
            cross = random.uniform(-1, 1) * min(front, GRID_WIDTH * sqrt(2) - front)  # the land is this wide here
            along = front + curve(cross) - 0.5
            x, z = (along + cross) / sqrt(2), (cross - along) / sqrt(2)
            if 0 < x < GRID_WIDTH and 0 < -z < GRID_HEIGHT:
                Flying(SPRAY, Vec3(x, self.sea.height_at(x, z), z))

    def press(self, key: str) -> None:
        if clock.monotonic() >= self._opened_at + DEAF_TIME:
            self.window.press(key)

    def stop_talking(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None

    def stop(self) -> None:
        """The sea is at once as usual."""
        self.stop_talking()
        self.hush, self._quiet_time = 0.0, 0.0
        self._age = self._leaving = self._second = self._reached_at = None
        self.sea.show(CALM)


def tide_at(age: float, leaving: float, second: float | None = None) -> Tide:
    """The water at this moment. leaving: seconds since it began to go away. second: since the second wave rose."""
    ebb = EBB * _gently((age - EBB_AT) / EBB_TIME)
    if age < WAVE_AT:
        return Tide(ebb=ebb) if ebb > 0 else CALM
    part = clamp((age - WAVE_AT) / (STOPS_AT - WAVE_AT), 0, 1)
    left = _gently(leaving / LEAVING_TIME)
    front = WAVE_STOPS - (WAVE_STOPS - WAVE_STARTS) * (1 - part) ** 1.7  # the land slows it down
    return Tide(
        ebb=ebb * (1 - part),
        front=front - (WAVE_STOPS + 6) * left,
        sea_front=WAVE_STARTS + SEA_SPEED * (age - WAVE_AT),
        ring=RING_STOPS * _gently(part * 1.5 - 0.5) - (RING_STOPS + 9) * left,
        crest=CREST * clamp((WAVE_STOPS - front) / (WAVE_STOPS - FIRST_LAND), 0, 1) * _gently(part * 6),
        swell=_gently(part * 4) * (1 - left),
        second_front=SECOND_STARTS + SECOND_SPEED * (second or 0.0),
        second_crest=SECOND_CREST * _gently(second or 0.0),
        second_swell=SECOND_SWELL * _gently(second or 0.0),
    )


def _gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)

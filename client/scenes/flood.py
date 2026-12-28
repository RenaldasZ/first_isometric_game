"""The wave at the end of the island's story. Only the player whose story has reached it sees it.

In the night everything goes silent and the sea draws back. Then a wave comes out of the dark, runs over the land
almost to the campfire, and stops. A voice speaks from it, and the water slowly goes away.
"""
import random
import time as clock
from math import sqrt

from ursina import Vec3, clamp, time

from client.core.state import GameState
from client.story.conversations import SEA_SPEAKS
from client.ui.conversation_window import ConversationWindow
from client.world.cleanup import destroy_all
from client.world.effects import SPRAY, CameraShake, Flying
from client.world.sea import CALM, Sea, Tide, curve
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
SHAKE = 0.05  # tiles
SPRAY_EVERY = 0.07  # seconds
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
        self._has_come = False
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
            if self._has_come or self._quiet_time < PEACE:
                return
            self._age, self._has_come, self._is_disturbed = 0.0, True, False
        hp = player.hp if player else 0
        if hp < self._player_hp or state.foe:
            self._is_disturbed = True  # somebody attacks: the player has to see that
            self.stop_talking()
        self._player_hp = hp

        before, self._age = self._age, self._age + time.dt
        if before < WAVE_AT <= self._age:
            sounds.play("flood")
        if before < SPEAKS_AT <= self._age:
            sounds.play("sea_voice")
            if not self._is_disturbed and not is_busy and player:
                self.window = ConversationWindow(SEA_SPEAKS, player.profile.name, self.stop_talking)
                self._opened_at = clock.monotonic()
        if self._age > SPEAKS_AT and not self.is_talking:
            self._leaving = (self._leaving or 0.0) + time.dt
        if self._leaving and self._leaving >= LEAVING_TIME:
            self.stop()
            return
        self.hush = clamp(self._age / HUSH_TIME, 0, 1) * (1 - (self._leaving or 0) / LEAVING_TIME)
        self.sea.show(tide_at(self._age, self._leaving or 0.0))
        self._shake_and_splash()

    def _shake_and_splash(self) -> None:
        front = self.sea.tide.front
        if not (WAVE_AT < self._age < STOPS_AT and front > FIRST_LAND):
            return
        power = (WAVE_STOPS - front) / (WAVE_STOPS - FIRST_LAND)
        self.shake.add(SHAKE * power)
        self._next_spray -= time.dt
        if self._next_spray <= 0:
            self._next_spray = SPRAY_EVERY / max(power, 0.2)
            cross = random.uniform(-front, front)  # the land is this wide here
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
        self.hush, self._age, self._leaving = 0.0, None, None
        self.sea.show(CALM)


def tide_at(age: float, leaving: float) -> Tide:
    """The water at this moment. leaving: seconds since it began to go away."""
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
    )


def _gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)

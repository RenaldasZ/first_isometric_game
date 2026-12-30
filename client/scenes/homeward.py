"""The end of the third chapter: the player sails home alone, and the sea begins to turn like a wheel."""
import time
from collections.abc import Callable
from math import atan2, cos, degrees, hypot, pi, sin

from ursina import Vec3, clamp

from client.core.unit import Unit
from client.story.conversations import THIRD_CHAPTER_ENDS
from client.ui.curtain import Curtain
from client.world.boat import DRAFT, Boat
from client.world.character import Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.crete import Crete
from client.world.sounds import sounds
from client.world.whirlpool import Whirlpool
from shared.places import Place
from shared.quests import Quest

BOARDS_IN, BOARDED_FOR = 0.7, 0.5  # seconds: it gets dark, and the player gets into the boat
ENDS_IN, ENDS_FOR = 2.2, 6.5  # the same for the end of the chapter
SAILS_FROM, WHIRL_AT = (25.0, 36.5), (29.0, 51.0)  # x and y on the map
SPEED, SPEEDS_UP_FOR = 1.5, 3.0  # tiles per second, seconds
WHIRL_BEGINS, WHIRL_GROWS_FOR = 3.6, 5.0  # seconds after the start
CAUGHT_AT = 4.9  # tiles from the middle
TURNS_FOR, ROUNDS = 8.0, 2.6  # seconds from there to the bottom, and how many times around
CAMERA_NEARS_FOR = 4.0  # seconds
PLAYER_STANDS = Vec3(0.10, 0.15, -0.30)  # in the boat, from its middle
ASKS_AGAIN_AFTER = 1.0  # seconds, if the server has not answered
MIST_LIFTS, MIST_LIFTS_FOR = 0.85, 5.0  # how much of it, seconds
VIEW = 11.0  # tiles from top to bottom


class Homeward:
    def __init__(self, on_leave: Callable[[], object]) -> None:
        """on_leave tells the server that the player is on the way home."""
        self.on_leave = on_leave
        self.is_awaited = False  # the player has clicked the boat and is on the way to it
        self.is_sailing = False
        self.wakes_ashore = False  # and it is still dark
        self._curtain: Curtain | None = None
        self._cast_off_at: float | None = None
        self._asks_at: float | None = None
        self._home: tuple[Vec3, Vec3] | None = None  # where the boat lay
        self._whirl: Whirlpool | None = None
        self._caught_at: float | None = None  # seconds after the start
        self._angle = 0.0  # where around the middle it was caught
        self._sounded = 0

    @property
    def is_under_way(self) -> bool:
        return self._curtain is not None or self.is_sailing

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        return quest.can_go_home and place.is_by_boat(player.tile)

    def refresh(self, player: Unit | None, place: Place, quest: Quest, crete: Crete) -> None:
        """Call it every frame on Crete."""
        if self.is_awaited and player and self.is_near(player, place, quest) and not player.is_moving:
            self.is_awaited = False
            self._curtain = Curtain("", when_dark=lambda: self._board(crete), fade_time=BOARDS_IN, dark_time=BOARDED_FOR, when_opens=self._cast_off)
        if self.is_sailing:
            self._sail(crete)
        if self._asks_at is not None and quest.can_go_home and time.monotonic() >= self._asks_at:
            self.on_leave()
            self._asks_at = time.monotonic() + ASKS_AGAIN_AFTER

    def _board(self, crete: Crete) -> None:
        self._home = Vec3(crete.boat.position), Vec3(crete.boat.rotation)
        if not self._whirl:
            self._whirl = Whirlpool(crete, WHIRL_AT)
        self.is_sailing, self._caught_at, self._sounded = True, None, 0

    def _cast_off(self) -> None:
        self._curtain = None
        self._cast_off_at = time.monotonic()
        sounds.play("wade", Vec3(SAILS_FROM[0], 0, -SAILS_FROM[1]), loudness=0.3)

    def _sail(self, crete: Crete) -> None:
        seconds = 0.0 if self._cast_off_at is None else time.monotonic() - self._cast_off_at
        whirl, boat, now = self._whirl, crete.boat, time.monotonic()
        part = clamp((seconds - WHIRL_BEGINS) / WHIRL_GROWS_FOR, 0, 1)
        whirl.show_size(part * part * (3 - 2 * part))
        self._sound(seconds)
        boat.sail.blow(now)
        if self._caught_at is None:
            gone = SPEED * (seconds * seconds / (2 * SPEEDS_UP_FOR) if seconds < SPEEDS_UP_FOR else seconds - SPEEDS_UP_FOR / 2)
            way = WHIRL_AT[0] - SAILS_FROM[0], WHIRL_AT[1] - SAILS_FROM[1]
            # Not straight at the middle: the sea takes the boat from its side.
            length = hypot(*way)
            ahead, aside = (way[0] / length, way[1] / length), (-way[1] / length, way[0] / length)
            bend = 3.4 * (gone / length) ** 2
            x, y = (start + a * gone + b * bend for start, a, b in zip(SAILS_FROM, ahead, aside))
            away = hypot(x - WHIRL_AT[0], y - WHIRL_AT[1])
            slope = 6.8 * gone / length ** 2
            heading = ahead[0] + aside[0] * slope, ahead[1] + aside[1] * slope
            boat.position = Vec3(x, whirl.height_at(away) - DRAFT + 0.035 * sin(now * 1.3), -y)
            boat.rotation = Vec3(2.2 * sin(now * 1.1 + 1), degrees(atan2(heading[0], -heading[1])), 3.0 * sin(now * 0.9))
            if away <= CAUGHT_AT:
                self._caught_at, self._angle = seconds, atan2(y - WHIRL_AT[1], x - WHIRL_AT[0])
                self._turn = boat.rotation_y
            return
        self._turn_around(boat, seconds - self._caught_at, now)
        if seconds - self._caught_at >= TURNS_FOR - ENDS_IN - 0.4 and not self._curtain:
            self._curtain = Curtain(THIRD_CHAPTER_ENDS, when_dark=lambda: self._sink(crete), fade_time=ENDS_IN, dark_time=ENDS_FOR, when_opens=self._finish)

    def _turn_around(self, boat: Boat, seconds: float, now: float) -> None:
        part = clamp(seconds / TURNS_FOR, 0, 1)
        away = CAUGHT_AT * (1 - part) ** 0.75
        angle = self._angle - 2 * pi * ROUNDS * part ** 1.7  # the nearer, the faster
        x, y = WHIRL_AT[0] + cos(angle) * away, WHIRL_AT[1] + sin(angle) * away
        # Its front goes where the water goes: around, and more and more inward.
        inward = 0.25 + 0.5 * part
        heading = sin(angle) - cos(angle) * inward, -cos(angle) - sin(angle) * inward
        wanted = degrees(atan2(heading[0], -heading[1]))
        turned = clamp(seconds / 1.2, 0, 1)
        self._turn += ((wanted - self._turn + 180) % 360 - 180) * (turned if turned < 1 else 1)
        whirl = self._whirl
        lean = degrees(atan2(whirl.height_at(away + 0.4) - whirl.height_at(max(away - 0.4, 0)), 0.8))
        boat.position = Vec3(x, whirl.height_at(away) - DRAFT * (1 + part) - 0.9 * part ** 6, -y)
        boat.rotation = Vec3(14 * part + 3 * sin(now * 2.3), self._turn, clamp(lean, 0, 38) + 3 * sin(now * 2.9))

    def _sound(self, seconds: float) -> None:
        """Low, slow and louder and louder."""
        moments = (WHIRL_BEGINS, WHIRL_BEGINS + 3.2, WHIRL_BEGINS + 6.0, WHIRL_BEGINS + 8.6)
        if self._sounded < len(moments) and seconds >= moments[self._sounded]:
            self._sounded += 1
            sounds.play("surge", loudness=0.30 + 0.16 * self._sounded, pitch=0.80 - 0.05 * self._sounded)

    def _sink(self, crete: Crete) -> None:
        """In the dark Crete becomes as it was, for whoever comes back to it."""
        self._bring_boat_home(crete)
        self._asks_at = 0.0
        self.wakes_ashore = True

    def _bring_boat_home(self, crete: Crete) -> None:
        self.is_sailing, self._cast_off_at = False, None
        if self._whirl:
            self._whirl.close()
        if self._home:
            crete.boat.position, crete.boat.rotation = self._home
            self._home = None

    def _finish(self) -> None:
        self._curtain = self._asks_at = None

    def seat(self, crete: Crete, player: Character | None) -> None:
        """Call it after the figures have moved: the boat carries the player."""
        if self.is_sailing and player:
            player.position = Vec3(*crete.boat.getParent().getRelativePoint(crete.boat, PLAYER_STANDS))
            player.rotation = Vec3(crete.boat.rotation)
            set_enabled(player.ring, False)

    @property
    def clears_air(self) -> float:
        """The haze over the sea must not hide the end. From 0 to 1."""
        if not self.is_sailing or self._cast_off_at is None:
            return 0.0
        return MIST_LIFTS * clamp((time.monotonic() - self._cast_off_at) / MIST_LIFTS_FOR, 0, 1)

    def looks_at(self, crete: Crete) -> tuple[float, float]:
        """First at the boat, and then at the middle of the wheel."""
        since = 0.0 if self._cast_off_at is None else time.monotonic() - self._cast_off_at - WHIRL_BEGINS
        part = clamp(since / CAMERA_NEARS_FOR, 0, 1)
        part = part * part * (3 - 2 * part)
        x, y = crete.boat.x - 0.6, -crete.boat.z - 0.6
        return x + (WHIRL_AT[0] - x) * part, y + (WHIRL_AT[1] - y) * part

    def stop(self, crete: Crete | None) -> None:
        if self._curtain:
            destroy_all(self._curtain)
        if crete:
            self._bring_boat_home(crete)
        self.is_awaited = self.wakes_ashore = False
        self._finish()

"""What the player sees when Polyphemus comes home: it gets dark, firewood falls, the sheep come in, and he closes the cave.

What happens after his words: see client/scenes/polyphemus.py.
"""
import time

from ursina import Vec3, clamp
from ursina import time as ursina_time

from client.core.state import GameState
from client.core.unit import Unit
from client.scenes.polyphemus import PolyphemusFight
from client.story.conversations import POLYPHEMUS_COUNTS
from client.ui.conversation_window import ConversationWindow
from client.world.bodies import show_moment
from client.world.cave import Cave
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.effects import DUST, STEP_DUST, STONES, CameraShake, Flying
from client.world.sounds import sounds
from shared.homecoming import FALLS_IN, HIS_TILE, ROLL_TIME, SETS_OFF, has_come

DUSK_TIME = 11.0  # seconds
PUSHES = 3
PUSH = 30 / 46  # part of the "roll" movement in which he pushes, see ROLL_KEYS in tools/polyphemus_moves.py
BLENDS_IN = 0.35  # seconds
SPEAKS_AFTER = 0.8  # seconds after he has come to the fire
DEAF_TIME = 0.7  # the player may still press the keys for something else
OPENING_SEEN_AT = (12.0, 19.0)  # tile
TALLER = 1.6  # tiles; the camera looks so much farther, because his head is high and the words are below
VIEW = 13.0  # tiles from top to bottom


def gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)


def rolled(seconds: float) -> float:
    """How far the stone has gone, from 0 to 1, so many seconds after he put his hands on it."""
    each = ROLL_TIME / PUSHES
    done = min(int(max(seconds, 0) / each), PUSHES)
    return min((done + gently((max(seconds, 0) - done * each) / (each * PUSH))) / PUSHES, 1.0)


class Homecoming:
    def __init__(self, shake: CameraShake) -> None:
        self.shake = shake
        self.dusk = 0.0  # 0 = day, 1 = night
        self.closed = 0.0  # 1 = the stone is in the opening
        self.window: ConversationWindow | None = None
        self.fight = PolyphemusFight(shake)
        self.has_heard = False  # the player has just read everything; game_scene.py tells it to the server
        self._stage = "day"
        self._has_talked = False
        self._opened_at = 0.0
        self._watched_at: tuple[float, float] | None = None  # what the camera looks at
        self._seconds = 0.0  # at the last frame; to notice what has just happened

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    @property
    def is_watched(self) -> bool:
        """The camera shows the opening too, and later the giant."""
        return self._stage in ("wood", "flock", "shut", "club", "beaten", "dawn") or self.is_talking or self._stage == "home" and not self._has_talked

    def refresh(self, state: GameState, cave: Cave, giant: Character | None, is_busy: bool) -> None:
        """giant: his figure, if he is there. is_busy: another conversation is open."""
        stage, seconds = state.cave_stage, state.cave_stage_lasts
        if stage != self._stage:
            self._stage, self._seconds = stage, 0.0 if seconds < 1 else seconds  # a newcomer does not hear what is over
            if stage in ("day", "dusk"):
                self._watched_at = None
                self._has_talked = False
        self._darken(cave, seconds)
        self._throw_firewood(cave, seconds)
        acting = self.fight.refresh(state, cave, giant, seconds)
        self._roll(cave, giant, seconds)
        if giant:
            giant.acting |= acting
        self._talk(state, seconds, is_busy)
        self._seconds = seconds

    def _has_just_passed(self, moment: float, seconds: float) -> bool:
        return self._seconds < moment <= seconds

    def _darken(self, cave: Cave, seconds: float) -> None:
        match self._stage:
            case "day" | "open":
                self.dusk = 0.0
            case "dusk":
                self.dusk = gently(seconds / DUSK_TIME)
            case "dawn":
                self.dusk = 1 - gently((seconds - SETS_OFF) / ROLL_TIME)
            case _:
                self.dusk = 1.0
        cave.show_outside(self.dusk)

    def _throw_firewood(self, cave: Cave, seconds: float) -> None:
        if self._stage != "wood":
            cave.firewood.show(99.0 if has_come(self._stage, "wood") else None)
            return
        cave.firewood.show(seconds)
        if self._has_just_passed(FALLS_IN, seconds):
            place = cave.firewood.place
            Flying(DUST, place + Vec3(0, 0.2, 0))
            Flying(STONES, place + Vec3(0, 0.1, 0))
            self.shake.add(0.22)
            sounds.play("boom", place, loudness=0.8, pitch=1.15)
            sounds.play("crack", place)
            for after, pitch in ((0.10, 1.25), (0.24, 1.0), (0.42, 1.4)):  # single logs
                sounds.play("fall", place, loudness=0.9, pitch=pitch, after=after)

    def _roll(self, cave: Cave, giant: Character | None, seconds: float) -> None:
        is_dawn = self._stage == "dawn"
        since = seconds - (SETS_OFF if is_dawn else 0)
        before = self._seconds - (SETS_OFF if is_dawn else 0)
        rolls = self._stage == "shut" or is_dawn
        if rolls:
            self.closed = 1 - rolled(since) if is_dawn else rolled(since)
        else:
            self.closed = float(has_come(self._stage, "home") and not has_come(self._stage, "dawn"))
        cave.show_stone(self.closed)
        amount = clamp(min(since, ROLL_TIME - since) / BLENDS_IN + 0.5, 0, 1) if rolls and since > 0 else 0.0
        if giant:
            giant.acting = {"roll": amount}
            if amount:
                giant.unit.looks_toward = (-1, 0)
                self._pose(giant, ROLL_TIME - since if is_dawn else since)
        if not rolls:
            return
        for i in range(PUSHES):
            if before < i * ROLL_TIME / PUSHES + 0.1 <= since:
                sounds.play("stone", cave.stone.position, loudness=1.6, pitch=0.72)
                Flying(STEP_DUST, cave.stone.position + Vec3(0.9, -cave.stone.y + 0.1, 0))
        ends = ROLL_TIME * (PUSHES - 1 + PUSH) / PUSHES
        if before < ends <= since:
            self.shake.add(0.12)
            sounds.play("boom", cave.stone.position, loudness=0.7, pitch=0.9)

    @staticmethod
    def _pose(giant: Character, seconds: float) -> None:
        """In the morning he does the same backward."""
        each = ROLL_TIME / PUSHES
        part = clamp(seconds / each, 0, PUSHES - 0.001) % 1
        show_moment(giant.body, "roll", part * giant.body.getDuration("roll"))

    def _talk(self, state: GameState, seconds: float, is_busy: bool) -> None:
        player, giant = state.player, state.polyphemus
        if not player or not giant or self._stage != "home":
            self.stop_talking()
            return
        if self.is_talking:
            giant.look_at(player)
        elif self._stage == "home" and seconds > SPEAKS_AFTER and not self._has_talked and not is_busy and giant.tile == HIS_TILE:
            self._has_talked = True
            self._opened_at = time.monotonic()
            player.look_at(giant)
            self.window = ConversationWindow(POLYPHEMUS_COUNTS, player.profile.name, self._end_talk)

    def press(self, key: str) -> None:
        if time.monotonic() >= self._opened_at + DEAF_TIME:
            self.window.press(key)

    def _end_talk(self) -> None:
        self.has_heard = True
        self.stop_talking()

    def stop_talking(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None

    def looks_at(self, player: Unit, giant: Unit | None) -> tuple[float, float]:
        """The place for the middle of the picture: between the player and what is watched."""
        other = giant.position if giant and has_come(self._stage, "home") else OPENING_SEEN_AT
        wanted = tuple((a + b) / 2 - TALLER / 2 for a, b in zip(player.position, other))
        part = min(ursina_time.dt * 2, 1)
        before = self._watched_at or wanted
        self._watched_at = tuple(old + (new - old) * part for old, new in zip(before, wanted))
        return self._watched_at

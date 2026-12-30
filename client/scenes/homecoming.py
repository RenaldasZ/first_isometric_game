"""What the player sees when Polyphemus comes home: it gets dark, firewood falls, the sheep come in, and he closes the cave.

Then he talks, and after the fight once more. The fight: see client/scenes/polyphemus.py.
"""
import time

from ursina import Vec3, clamp
from ursina import time as ursina_time

from client.core.state import GameState
from client.core.unit import Unit
from client.scenes.fleece_gift import FleeceGift
from client.scenes.polyphemus import PolyphemusFight
from client.story.conversations import (
    GIVES_FLEECE, LOWERS_WEAPON, POLYPHEMUS_COUNTS, POLYPHEMUS_LETS_GO, POLYPHEMUS_LETS_GO_AGAIN, POLYPHEMUS_TELLS, Conversation,
)
from client.ui.conversation_window import ConversationWindow
from client.world.bodies import show_moment
from client.world.cave import Cave
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.effects import DUST, STEP_DUST, STONES, CameraShake, Flying
from client.world.sounds import sounds
from shared.homecoming import FALLS_IN, HIS_TILE, ROLL_TIME, SETS_OFF, Stage, has_come

DUSK_TIME = 11.0  # seconds
PUSHES = 3
PUSH = 30 / 46  # part of the "roll" movement in which he pushes, see ROLL_KEYS in tools/polyphemus_moves.py
BLENDS_IN = 0.35  # seconds
SPEAKS_AFTER = 0.8  # seconds after a stage with a conversation begins
TALKS: dict[Stage, Conversation] = {"home": POLYPHEMUS_COUNTS, "peace": POLYPHEMUS_TELLS, "open": POLYPHEMUS_LETS_GO}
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
        self.gift = FleeceGift()
        self._gets_gift = False  # this player hears his story for the first time
        self.has_heard = False  # the player has just read everything; game_scene.py tells it to the server
        self._stage = "day"
        self._talked: set[Stage] = set()  # in which stages the player has already heard him
        self._talk_began: Stage = "day"  # in which stage the open conversation has begun
        self._is_taking_weapon = False  # from the ground, after the conversation
        self._opened_at = 0.0
        self._watched_at: tuple[float, float] | None = None  # what the camera looks at
        self._seconds = 0.0  # at the last frame; to notice what has just happened

    @property
    def is_talking(self) -> bool:
        return self.window is not None or self._is_taking_weapon or self.gift.is_under_way

    @property
    def is_watched(self) -> bool:
        """The camera shows the opening too, and later the giant."""
        return self._stage in ("wood", "flock", "shut", "club", "beaten", "rises", "dawn") or self.is_talking or self._stage in ("home", "peace") and self._stage not in self._talked

    def refresh(self, state: GameState, cave: Cave, giant: Character | None, hero: Character | None, is_busy: bool) -> None:
        """giant: his figure, if he is there. hero: the figure of the player. is_busy: another conversation is open."""
        stage, seconds = state.cave_stage, state.cave_stage_lasts
        if stage != self._stage:
            self._stage, self._seconds = stage, 0.0 if seconds < 1 else seconds  # a newcomer does not hear what is over
            if stage in ("day", "dusk"):
                self._watched_at = None
                self._talked.clear()
                self.gift.forget()
                self._gets_gift = False
        self._darken(cave, seconds)
        self._throw_firewood(cave, seconds)
        acting = self.fight.refresh(state, cave, giant, seconds)
        self._roll(cave, giant, seconds)
        if giant:
            giant.acting |= acting
        self._talk(state, seconds, is_busy)
        if hero:
            self._lower_weapon(hero)
        self._give_fleece(giant, hero, seconds)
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
        # Whoever reads slowly may finish his story while he already goes to open the cave.
        is_over = self._stage != self._talk_began and self._talk_began != "peace"
        if not player or not giant or self.window and is_over:
            self.stop_talking()
            return
        if self.window:
            if self._stage in ("home", "open"):  # he does not turn while he sits
                giant.look_at(player)
        elif self._may_talk(player, giant, seconds) and not self.is_talking and not is_busy:
            self._talked.add(self._stage)
            self._talk_began = self._stage
            self._opened_at = time.monotonic()
            player.look_at(giant)
            if self._stage == "peace":
                self._gets_gift = not state.quest.knows_father
            says_less = self._stage == "open" and not self._gets_gift
            self.window = ConversationWindow(POLYPHEMUS_LETS_GO_AGAIN if says_less else TALKS[self._stage], player.profile.name, self._end_talk)

    def _give_fleece(self, giant: Character | None, hero: Character | None, seconds: float) -> None:
        """He holds it from the moment when the stone is rolled away, and throws it when he says so."""
        if not giant or not hero or not hero.unit.is_alive:
            if not self.gift.is_taken:
                self.gift.forget()
            return
        if self._gets_gift and (self._stage == "open" or self._stage == "dawn" and seconds >= SETS_OFF + ROLL_TIME + BLENDS_IN):
            self.gift.show(giant)
        if self.window and self.window.conversation[self.window.line_number][1] == GIVES_FLEECE:
            self.gift.throw()
        giant.acting |= self.gift.refresh(giant, hero)

    def _may_talk(self, player: Unit, giant: Unit, seconds: float) -> bool:
        if self._stage not in TALKS or self._stage in self._talked or seconds <= SPEAKS_AFTER or not player.is_alive:
            return False
        if self._stage == "open":  # he lets go only those who have made peace with him
            return "peace" in self._talked and giant.tile == HIS_TILE
        return self._stage == "peace" or giant.tile == HIS_TILE

    def _lower_weapon(self, hero: Character) -> None:
        """It lies on the ground from the moment when the player says so, and until the conversation ends."""
        lines = [words for _, words in self.window.conversation[:self.window.line_number + 1]] if self.window else []
        hero.castaway.lay_weapon(LOWERS_WEAPON in lines and hero.unit.is_armed)
        self._is_taking_weapon = not self.window and hero.castaway.laying is not None

    def press(self, key: str) -> None:
        if self.window and time.monotonic() >= self._opened_at + DEAF_TIME:
            self.window.press(key)

    def _end_talk(self) -> None:
        self.has_heard = self._talk_began != "open"  # nobody waits for the last words
        if self._talk_began == "open":
            self.gift.throw()  # whoever does not listen gets it too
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

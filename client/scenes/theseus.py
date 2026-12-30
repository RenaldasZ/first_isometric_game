"""The older brother of the players. He sits wounded in the deepest room of the labyrinth."""
from collections.abc import Callable
from dataclasses import replace

from ursina import clamp, time

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import (
    THESEUS, THESEUS_AFTER, THESEUS_CHEERED, THESEUS_LAUGHS_AT, THESEUS_LEAVES, THESEUS_LISTENS, THESEUS_MEETS, THESEUS_SAILS, THESEUS_WAITS, Conversation,
)
from client.world.bodies import show_moment
from client.world.cleanup import set_enabled
from shared.crete import THESEUS_CROWD_TILE
from shared.labyrinth import is_deep
from shared.quests import Quest, is_gone, place_of

LOOKS_AWAY_FROM_WALL = (0, 1)
LOOKS_AT_CROWD, LOOKS_AT_LAND = (0.5, 1), (0.6, -1)
TO_WALL = 0.14  # tiles: so much closer to the wall than the middle of his tile
# See tools/theseus_moves.py. In seconds.
SITS_LAST, TALK_LASTS, LAUGH_LASTS = 12.0, 4.0, 3.6
LOOKS_UP_IN, LAUGHS_IN = 0.7, 0.25


class Theseus(Speaker):
    turns_to_player = False  # he cannot stand up

    def __init__(self, on_talked: Callable[[], object], on_leave: Callable[[], object]) -> None:
        """on_leave: they have agreed to follow the thread."""
        super().__init__("theseus", THESEUS, LOOKS_AWAY_FROM_WALL, on_talked)
        self.on_leave = on_leave
        self._has_agreed = False
        x, y = self.unit.tile
        self.unit.position = x, y - TO_WALL
        self._age = 0.0  # seconds since he was made
        self._talks = 0.0  # 1 = he looks up at the player
        self._laugh_age = LAUGH_LASTS  # seconds since he began to laugh
        self._laughs = 0.0  # how much of that is seen

    def name_for(self, quest: Quest) -> str:
        return "Tesėju" if quest.has_met_theseus else "vyru prie sienos"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        self._has_agreed = quest.leads_out
        if quest.leads_out:
            return THESEUS_LISTENS
        return self.chat(THESEUS_WAITS) if quest.has_met_theseus else THESEUS_MEETS

    def _finish(self) -> None:
        super()._finish()
        if self._has_agreed:
            self.on_leave()

    @property
    def _is_joking(self) -> bool:
        """He has just heard how he should have written."""
        return self.is_talking and self.window.conversation is THESEUS_MEETS and self.window.line_number == THESEUS_LAUGHS_AT

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        """Call it every frame, also while nobody is near him."""
        set_enabled(self.character, not quest.is_free)
        self._move()
        # Nobody knows yet who sits there. Later his name is not seen over the walls.
        self.character.has_no_signs = not quest.has_met_theseus or not player or not is_deep(player.tile) or quest.is_free
        super().refresh(player, quest, is_hunted)

    def _move(self) -> None:
        self._age += time.dt
        self._laugh_age = self._laugh_age + time.dt if self._is_joking or self._laughs > 0 else 0.0
        laughs_now = self._is_joking and self._laugh_age < LAUGH_LASTS - LAUGHS_IN
        self._laughs = clamp(self._laughs + (time.dt if laughs_now else -time.dt) / LAUGHS_IN, 0, 1)
        self._talks = clamp(self._talks + (time.dt if self.is_talking else -time.dt) / LOOKS_UP_IN, 0, 1)
        self.character.acting = {"sit_laugh": _smooth(self._laughs), "sit_talk": _smooth(self._talks), "sit_wounded": 1.0}
        body = self.character.body
        show_moment(body, "sit_wounded", self._age % SITS_LAST)
        if self._talks > 0:
            show_moment(body, "sit_talk", self._age % TALK_LASTS)
        if self._laughs > 0:
            show_moment(body, "sit_laugh", self._laugh_age)


def _smooth(part: float) -> float:
    return part * part * (3 - 2 * part)


class TheseusOnCrete(Speaker):
    """First in the crowd before the palace, and then by his ship."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("theseus", THESEUS, LOOKS_AT_CROWD, on_talked, THESEUS_CROWD_TILE)
        self.character.look = replace(self.character.look, seen_height=None)  # he stands

    def name_for(self, quest: Quest) -> str:
        return "Tesėju"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if quest.asterius == "led":
            return THESEUS_CHEERED
        if quest.asterius == "asked":
            return THESEUS_SAILS
        return self.chat(THESEUS_LEAVES if quest.asterius == "parted" else THESEUS_AFTER)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        set_enabled(self.character, quest.is_free and not is_gone("theseus", quest))
        self.character.has_no_signs = not self.character.enabled
        tile = place_of("theseus", quest) if quest.is_free else THESEUS_CROWD_TILE
        if tile != self.unit.tile:
            self.unit.tile = self.unit.position = tile
            self.looks_toward = self.unit.looks_toward = LOOKS_AT_CROWD if tile == THESEUS_CROWD_TILE else LOOKS_AT_LAND
        super().refresh(player, quest, is_hunted)

"""The daughter of Minos, who waits in the yard where people leap over bulls."""
from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.scenes.thread_gift import ThreadGift
from client.story.conversations import ARIADNE, ARIADNE_ALONE, ARIADNE_ASKS, ARIADNE_BUSY, ARIADNE_GIVES, ARIADNE_MEETS, ARIADNE_TEACHES, ARIADNE_WAITS, Conversation
from client.world.character import Character
from client.world.cleanup import set_enabled
from shared.crete import ARIADNE_ASIDE_TILE
from shared.quests import Quest

LOOKS_AT_SAND = (0.15, 1)
LOOKS_AWAY = (0.6, 1)


class Ariadne(Speaker):
    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("ariadne", ARIADNE, LOOKS_AT_SAND, on_talked)
        self.gift = ThreadGift(self.character)
        self.hero: Character | None = None  # the figure of the player
        self._ball = self.character.body.findAllMatches("**/thread")  # at her belt
        self._has_given = False  # but the server has not answered yet

    def name_for(self, quest: Quest) -> str:
        return "Ariadne" if quest.has_met_ariadne else "mergina"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if not quest.has_met_ariadne:
            return ARIADNE_MEETS
        if quest.awaits_thread:
            return ARIADNE_GIVES
        return self.chat(ARIADNE_TEACHES if quest.learns_leap else ARIADNE_WAITS)

    @property
    def is_talking(self) -> bool:
        return super().is_talking or self.gift.is_on

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        """First she gives the ball, and then they talk about it."""
        super().talk(player, quest, is_hunted)
        if quest.awaits_thread and self.hero:
            set_enabled(self.window, False)
            self.gift.begin(self.hero)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if self.gift.is_on and self.gift.taker is not self.hero:
            self.stop_talking()  # after a lost connection the player has a new figure
        if self.gift.is_on:
            self.gift.refresh()
            if not self.gift.is_on:
                self._has_given = True
                set_enabled(self.window, True)
        self._wear_ball(not (quest.has_thread or self.gift.is_off_belt or self._has_given))
        set_enabled(self.character, not quest.is_free)
        self.character.has_no_signs = not quest.has_met_ariadne or quest.is_free  # nobody has told her name yet
        super().refresh(player, quest, is_hunted)

    def press(self, key: str) -> None:
        if not self.gift.is_on:
            super().press(key)

    def _wear_ball(self, is_worn: bool) -> None:
        for part in self._ball:
            part.show() if is_worn else part.hide()

    def stop_talking(self) -> None:
        self.gift.stop()
        self._has_given = False  # somebody has interrupted her
        super().stop_talking()

    def _finish(self) -> None:
        gave = self._has_given
        super()._finish()
        self._has_given = gave


class AriadneOnCrete(Speaker):
    """Away from the others."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("ariadne", ARIADNE, LOOKS_AWAY, on_talked, ARIADNE_ASIDE_TILE)
        for part in self.character.body.findAllMatches("**/thread"):  # she has given it away
            part.hide()

    def name_for(self, quest: Quest) -> str:
        return "Ariadne"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if quest.asterius == "cheered":
            return ARIADNE_ASKS
        return self.chat(ARIADNE_BUSY if quest.asterius == "led" else ARIADNE_ALONE)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        set_enabled(self.character, quest.is_free and quest.asterius != "sailed")
        self.character.has_no_signs = not self.character.enabled
        super().refresh(player, quest, is_hunted)

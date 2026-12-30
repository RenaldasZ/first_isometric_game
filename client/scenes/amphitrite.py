"""The queen of the sea, who meets the player before the palace and has the ring of Minos."""
from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.ring_gift import RingGift
from client.scenes.speaker import Speaker
from client.story.conversations import AMPHITRITE, AMPHITRITE_MEETS, AMPHITRITE_SENDS, AMPHITRITE_WAITS, Conversation
from client.ui.conversation_window import ConversationWindow
from client.world.character import Character
from shared.quests import Quest

LOOKS_AT_ROAD = (0.35, 1)


class Amphitrite(Speaker):
    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("amphitrite", AMPHITRITE, LOOKS_AT_ROAD, on_talked)
        self.gift = RingGift(self.character)
        self.hero: Character | None = None  # the figure of the player
        self._hero_name = ""

    def name_for(self, quest: Quest) -> str:
        return "moterimi" if quest.ring == "none" else "Amfitrite"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        return AMPHITRITE_MEETS if quest.ring == "none" else self.chat(AMPHITRITE_WAITS)

    @property
    def is_talking(self) -> bool:
        return super().is_talking or self.gift.is_on

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        super().talk(player, quest, is_hunted)
        self._hero_name = player.profile.name
        if quest.ring == "none":
            self.window.on_end = self._give_ring

    def _give_ring(self) -> None:
        self.close_window()
        if self.hero:
            self.gift.begin(self.hero)
        else:
            self._finish()

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if self.gift.is_on and self.gift.taker is not self.hero:
            self.stop_talking()  # after a lost connection the player has a new figure
        if self.gift.is_on:
            self.gift.refresh()
            if not self.gift.is_on:
                self.window = ConversationWindow(AMPHITRITE_SENDS, self._hero_name, self._finish)
        self.character.has_no_signs = quest.ring == "none" or self.gift.is_on  # nobody has told her name yet
        super().refresh(player, quest, is_hunted)

    def stop_talking(self) -> None:
        self.gift.stop()
        super().stop_talking()

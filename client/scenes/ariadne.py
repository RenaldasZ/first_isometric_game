"""The daughter of Minos, who waits in the yard where people leap over bulls."""
from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import ARIADNE, ARIADNE_MEETS, ARIADNE_TEACHES, ARIADNE_WAITS, Conversation
from shared.quests import Quest

LOOKS_AT_SAND = (0.15, 1)


class Ariadne(Speaker):
    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("ariadne", ARIADNE, LOOKS_AT_SAND, on_talked)

    def name_for(self, quest: Quest) -> str:
        return "Ariadne" if quest.has_met_ariadne else "mergina"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if not quest.has_met_ariadne:
            return ARIADNE_MEETS
        return self.chat(ARIADNE_TEACHES if quest.learns_leap else ARIADNE_WAITS)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        self.character.has_no_signs = not quest.has_met_ariadne  # nobody has told her name yet
        super().refresh(player, quest, is_hunted)

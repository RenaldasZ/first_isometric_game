from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import (
    AITHRA, AITHRA_AFRAID, AITHRA_FOOD, AITHRA_LATER, AITHRA_NIGHT, AITHRA_RETURNED,
    AITHRA_SEES_SWORDS, AITHRA_TASK, Conversation,
)
from shared.quests import Quest

LOOKS_AT_SEA = (1, 1)


class Aithra(Speaker):
    """The woman by the olive tree."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("island", "aithra", AITHRA, LOOKS_AT_SEA, on_talked)

    def name_for(self, quest: Quest) -> str:
        return "Aitra"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if is_hunted:
            return AITHRA_AFRAID
        if quest.gets_more_food:
            return AITHRA_FOOD
        if quest.stage == "returned":
            return self.chat(AITHRA_RETURNED + AITHRA_LATER[1:])  # she knows who sent the boars
        if quest.stage in ("growing", "warned"):
            return self.chat(AITHRA_NIGHT if quest.is_night else AITHRA_LATER)
        if quest.stage == "lifted" and player.weapon == "swords":
            return AITHRA_SEES_SWORDS
        return AITHRA_TASK[quest.stage]

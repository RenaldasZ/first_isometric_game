from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import HERACLES, HERACLES_LATER, HERACLES_MEETS, Conversation
from shared.quests import Quest

LOOKS_AT_CLEARING = (0.3, 1)


class Heracles(Speaker):
    """The big man with a lion skin in the clearing of the forest."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("forest", "heracles", HERACLES, LOOKS_AT_CLEARING, on_talked)

    def name_for(self, quest: Quest) -> str:
        return "Herakliu" if quest.has_met_heracles else "nepažįstamuoju"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        return self.chat(HERACLES_LATER) if quest.has_met_heracles else HERACLES_MEETS

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        self.character.has_no_signs = not quest.has_met_heracles  # nobody knows his name yet
        super().refresh(player, quest, is_hunted)

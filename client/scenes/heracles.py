from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import (
    HERACLES, HERACLES_AFTER_HUNT, HERACLES_AFTER_LYCAON, HERACLES_HUNT_WAITS, HERACLES_LATER, HERACLES_MEETS,
    HERACLES_ON_WOLVES, HERACLES_PRAISES, HERACLES_TEACHES, HERACLES_WAITS, Conversation,
)
from shared.quests import Quest

LOOKS_AT_CLEARING = (0.3, 1)


class Heracles(Speaker):
    """The big man with a lion skin in the clearing of the forest."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("forest", "heracles", HERACLES, LOOKS_AT_CLEARING, on_talked)

    def name_for(self, quest: Quest) -> str:
        return "Herakliu" if quest.has_met_heracles else "nepažįstamuoju"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if not quest.has_met_heracles:
            return HERACLES_MEETS
        match quest.lesson:
            case "none":
                return HERACLES_TEACHES[player.weapon]
            case "practice":
                return HERACLES_PRAISES if quest.is_drilled else HERACLES_WAITS
        if quest.lycaon == "beaten":
            return HERACLES_AFTER_LYCAON
        if quest.lycaon != "none":
            return self.chat(HERACLES_LATER)
        match quest.wolf_hunt:
            case "none":
                return HERACLES_ON_WOLVES
            case "hunting":
                return HERACLES_HUNT_WAITS
            case "beaten":
                return HERACLES_AFTER_HUNT
            case _:
                return self.chat(HERACLES_LATER)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        self.character.has_no_signs = not quest.has_met_heracles  # nobody knows his name yet
        super().refresh(player, quest, is_hunted)

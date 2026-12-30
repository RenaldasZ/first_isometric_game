"""The king of Crete, who stands before his throne."""
from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.ring_throw import RingThrow
from client.scenes.speaker import Speaker
from client.story.conversations import MINOS, MINOS_MEETS, MINOS_SENDS, MINOS_WAITS, Conversation
from client.ui.conversation_window import ConversationWindow
from shared.quests import Quest

LOOKS_AT_DOOR = (0, 1)


class Minos(Speaker):
    """In the middle of the first conversation he throws his ring into the sea."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("minos", MINOS, LOOKS_AT_DOOR, on_talked)
        self.throw = RingThrow(self.character)
        self.has_thrown = False  # to the player who plays now
        self._hero_name = ""

    def name_for(self, quest: Quest) -> str:
        return "Minu" if quest.has_met_minos else "karaliumi"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        return self.chat(MINOS_WAITS) if quest.has_met_minos else MINOS_MEETS

    @property
    def is_talking(self) -> bool:
        return super().is_talking or self.throw.is_on

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        super().talk(player, quest, is_hunted)
        self._hero_name = player.profile.name
        if not quest.has_met_minos:
            self.has_thrown = False
            self.window.on_end = self._throw_ring

    def _throw_ring(self) -> None:
        self.close_window()
        self.throw.begin()

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if self.throw.is_on:
            self.throw.refresh()
            if not self.throw.is_on:
                self.has_thrown = True
                self.window = ConversationWindow(MINOS_SENDS, self._hero_name, self._finish)
        ring = self.character.body.find("**/ring")
        ring.hide() if quest.has_met_minos or self.has_thrown or self.throw.is_gone else ring.show()
        self.character.has_no_signs = not quest.has_met_minos or self.throw.is_on  # nobody has told his name yet
        super().refresh(player, quest, is_hunted)

    def stop_talking(self) -> None:
        self.throw.stop()
        super().stop_talking()

    def forget(self) -> None:
        """Another player comes, and for them the ring is on his finger."""
        self.stop_talking()
        self.times_chatted, self.has_thrown = 0, False

"""The king of Crete, who stands before his throne."""
from collections.abc import Callable

from client.core.unit import Unit
from client.scenes.ring_return import RingReturn
from client.scenes.ring_throw import RingThrow
from client.scenes.speaker import Speaker
from client.story.conversations import MINOS, MINOS_ALLOWS, MINOS_ALONE, MINOS_ANSWERS, MINOS_MEETS, MINOS_RESTS, MINOS_SENDS, MINOS_WAITS, Conversation
from client.ui.conversation_window import ConversationWindow
from client.world.character import Character
from shared.quests import Quest

LOOKS_AT_DOOR = (0, 1)


class Minos(Speaker):
    """In the middle of the first conversation he throws his ring into the sea. Later the player brings it back."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("minos", MINOS, LOOKS_AT_DOOR, on_talked)
        self.throw, self.getting = RingThrow(self.character), RingReturn(self.character)
        self.hero: Character | None = None  # the figure of the player
        self.has_thrown = False  # to the player who plays now
        self.has_got = False  # the ring, back from this player
        self._hero_name = ""

    def name_for(self, quest: Quest) -> str:
        return "Minu" if quest.has_met_minos else "karaliumi"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if not quest.has_met_minos:
            return MINOS_MEETS
        if quest.brings_ring:
            return MINOS_ALLOWS
        if quest.is_free:
            return MINOS_ANSWERS if quest.asterius == "told" else self.chat(MINOS_ALONE)
        # The player who has the ring but has not heard Poseidon yet must not be told that it is in the sea.
        return self.chat(MINOS_RESTS if quest.ring == "returned" else MINOS_WAITS if quest.ring == "none" else MINOS_WAITS[1:])

    @property
    def is_talking(self) -> bool:
        return super().is_talking or self.scene_now is not None

    @property
    def scene_now(self) -> RingThrow | None:
        """What the camera watches."""
        return next((part for part in (self.throw, self.getting) if part.is_on), None)

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        super().talk(player, quest, is_hunted)
        self._hero_name = player.profile.name
        if not quest.has_met_minos:
            self.has_thrown = False
            self.window.on_end = self._throw_ring
        elif quest.brings_ring and self.hero:  # first he looks at it, and only then says something
            self.close_window()
            self.has_got = False
            self.getting.begin(self.hero)

    def _throw_ring(self) -> None:
        self.close_window()
        self.throw.begin()

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if self.throw.is_on:
            self.throw.refresh()
            if not self.throw.is_on:
                self.has_thrown = True
                self.window = ConversationWindow(MINOS_SENDS, self._hero_name, self._finish)
        if self.getting.is_on and self.getting.giver is not self.hero:
            self.stop_talking()  # after a lost connection the player has a new figure
        if self.getting.is_on:
            self.getting.refresh()
            if not self.getting.is_on:
                self.has_got = True
                self.window = ConversationWindow(MINOS_ALLOWS, self._hero_name, self._finish)
        ring = self.character.body.find("**/ring")
        ring.show() if self._has_ring(quest) else ring.hide()
        self.character.has_no_signs = not quest.has_met_minos or self.scene_now is not None  # nobody has told his name yet
        super().refresh(player, quest, is_hunted)

    def _has_ring(self, quest: Quest) -> bool:
        """On his finger."""
        if self.getting.is_on:
            return not self.getting.is_gone
        if quest.ring == "returned" or self.has_got:
            return True
        return not quest.has_met_minos and not self.has_thrown and not self.throw.is_gone

    def stop_talking(self) -> None:
        self.throw.stop()
        self.getting.stop()
        super().stop_talking()

    def forget(self) -> None:
        """Another player comes, and for them the ring is on his finger."""
        self.stop_talking()
        self.times_chatted, self.has_thrown, self.has_got = 0, False, False

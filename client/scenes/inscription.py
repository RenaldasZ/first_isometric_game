"""The words that Theseus carved under the heavy stone. The player reads them after lifting it.

Whoever dies while lifting wakes up far away and reads them after coming back to the stone.
"""
import time

from client.core.unit import Unit
from client.scenes.heavy_stone import HeavyStone
from client.story.conversations import UNDER_THE_STONE
from client.ui.conversation_window import ConversationWindow
from client.world.cleanup import destroy_all
from shared.quests import LIFT_TIME

PAUSE = 0.4  # seconds between the end of the lifting and the words


class Inscription:
    def __init__(self) -> None:
        self.window: ConversationWindow | None = None
        self._opens_at: float | None = None
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    def stone_goes_up(self) -> None:
        self._opens_at = time.monotonic() + LIFT_TIME + PAUSE

    def refresh(self, player: Unit | None, is_busy: bool) -> None:
        """is_busy means that another conversation is open."""
        if not player or player.hp < self._player_hp:
            self.stop_talking()  # somebody attacks: no time for words
        self._player_hp = player.hp if player else 0
        is_time = self._opens_at is not None and time.monotonic() >= self._opens_at
        if is_time and player and player.is_alive and HeavyStone.is_near(player) and not is_busy:
            self._opens_at = None
            self.window = ConversationWindow(UNDER_THE_STONE, player.profile.name, self.stop_talking)

    def stop_talking(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None

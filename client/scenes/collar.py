"""What the player finds when the leader of the boars falls: a bronze collar with the sign of a spear.

The camera comes close to it. Whoever was dead at that moment finds it after coming back, if the body still lies there.
"""
import time

from client.core.state import GameState
from client.core.unit import Unit
from client.story.conversations import COLLAR_FOUND
from client.ui.conversation_window import ConversationWindow
from client.world.cleanup import destroy_all
from shared.units import distance

FALLING_TIME = 3.2  # seconds from the last blow until he lies still
PATIENCE = 0.5  # seconds after that; then the task tells about the collar to whoever is far away
SEES_COLLAR_FROM = 5.0  # tiles


class Collar:
    def __init__(self) -> None:
        self.window: ConversationWindow | None = None
        self.leader: Unit | None = None  # the beaten one whose collar was not seen yet, or is seen now
        self._was_awaiting = False
        self._opens_at = 0.0
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    @property
    def is_waiting(self) -> bool:
        """The player will find it in a moment, and must not know about it yet."""
        return self.leader is not None and not self.is_talking and time.monotonic() < self._opens_at + PATIENCE

    def refresh(self, state: GameState, is_busy: bool) -> None:
        """is_busy means that another conversation is open."""
        player = state.player
        if self.is_talking and (not player or player.hp < self._player_hp):
            self.stop_talking()  # somebody attacks: no time for words
        self._player_hp = player.hp if player else 0
        if self._was_awaiting and state.quest.stage == "proved":
            self.leader = next((unit for unit in state.units.values() if unit.kind == "boar_leader"), None)
            self._opens_at = time.monotonic() + FALLING_TIME
        self._was_awaiting = state.quest.awaits_leader
        if not self.leader or self.is_talking:
            return
        if self.leader not in state.units.values() or state.quest.stage != "proved":
            self.leader = None  # too late
        elif player and player.is_alive and not player.is_moving and not is_busy and time.monotonic() >= self._opens_at:
            if distance(player.tile, self.leader.tile) <= SEES_COLLAR_FROM:
                self.window = ConversationWindow(COLLAR_FOUND, player.profile.name, self.stop_talking)

    def stop_talking(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None
            self.leader = None

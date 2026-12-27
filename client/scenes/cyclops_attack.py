"""What the player sees of the attack: the cyclops comes ashore, and his last words when he falls."""
import time

from client.core.state import GameState
from client.core.unit import Unit
from client.story.conversations import CYCLOPS_CALLED, CYCLOPS_COMES, CYCLOPS_FALLS, Conversation
from client.ui.conversation_window import ConversationWindow
from client.world.cleanup import destroy_all
from client.world.sounds import sounds

FALLING_TIME = 1.3  # seconds from the last blow to the words: he is on his knees
DEAF_TIME = 0.7  # the player still presses the keys of the fight


class CyclopsAttack:
    def __init__(self) -> None:
        self.window: ConversationWindow | None = None
        self.shows_sea = False  # the camera looks at the cyclops, not at the player
        self._seen_id: str | None = None  # the cyclops whose coming was already shown
        self._was_awaiting = False
        self._speaks_at: float | None = None
        self._opened_at = 0.0
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    def refresh(self, state: GameState, is_busy: bool) -> None:
        """is_busy means that another conversation is open."""
        player = state.player
        if not player:
            self.stop_talking()
            return
        if self.is_talking and player.hp < self._player_hp:
            self.stop_talking()  # somebody attacks: no time for words
        self._player_hp = player.hp

        quest = state.quest
        if self._was_awaiting and quest.stage == "won":
            self._speaks_at = time.monotonic() + FALLING_TIME
        self._was_awaiting = quest.awaits_cyclops
        if is_busy or self.is_talking:
            return
        if self._speaks_at and time.monotonic() >= self._speaks_at:
            self._speaks_at = None
            self._talk(CYCLOPS_FALLS, player)
        enemy_id = next(iter(state.living_enemies), None)
        if state.is_hunted and enemy_id != self._seen_id:
            self._seen_id = enemy_id
            self._talk(CYCLOPS_COMES if quest.awaits_cyclops else CYCLOPS_CALLED, player)
            self.shows_sea = True
            sounds.play("dread")

    def press(self, key: str) -> None:
        if time.monotonic() >= self._opened_at + DEAF_TIME:
            self.window.press(key)

    def _talk(self, conversation: Conversation, player: Unit) -> None:
        self._opened_at = time.monotonic()
        self.window = ConversationWindow(conversation, player.profile.name, self.stop_talking)

    def stop_talking(self) -> None:
        self.shows_sea = False
        if self.window:
            destroy_all(self.window)
            self.window = None

from client.config import FRIEND_COLOR
from client.core.unit import Unit
from client.story.conversations import AITHRA, AITHRA_FIRST_MORNING, AITHRA_LATER
from client.ui.conversation_window import ConversationWindow
from client.world.character import Character
from client.world.cleanup import destroy_all
from shared.units import distance
from shared.world import AITHRA_TILE

TALK_DISTANCE = 2.3  # tiles
LOOKS_AT_SEA = (1, 1)


class Aithra:
    """The woman by the olive tree and the conversation with her.

    Every player talks to her separately, so the server does not know about the conversations yet.
    """

    def __init__(self) -> None:
        self.unit = Unit(AITHRA_TILE, kind="aithra")
        self.unit.looks_toward = LOOKS_AT_SEA
        self.character = Character(self.unit, FRIEND_COLOR, name=AITHRA)
        self.character.refresh()
        self.window: ConversationWindow | None = None
        self.is_awaited = False  # the player clicked her and is on the way
        self.times_talked = 0
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    def is_near(self, player: Unit) -> bool:
        return player.is_alive and distance(player.tile, self.unit.tile) <= TALK_DISTANCE

    def refresh(self, player: Unit | None) -> None:
        if self.is_talking and (not player or player.hp < self._player_hp):
            self.stop_talking()  # somebody attacks: no time for words
        if player and self.is_awaited and self.is_near(player) and not player.is_moving:
            self.talk(player)
        self.character.refresh()

    def talk(self, player: Unit) -> None:
        self.is_awaited = False
        if self.times_talked == 0:
            conversation = AITHRA_FIRST_MORNING
        else:
            conversation = AITHRA_LATER[(self.times_talked - 1) % len(AITHRA_LATER)]
        self._player_hp = player.hp
        self.unit.look_at(player)
        player.look_at(self.unit)
        self.window = ConversationWindow(conversation, player.profile.name, self._finish)

    def _finish(self) -> None:
        self.times_talked += 1
        self.stop_talking()

    def stop_talking(self) -> None:
        destroy_all(self.window)
        self.window = None
        self.unit.looks_toward = LOOKS_AT_SEA

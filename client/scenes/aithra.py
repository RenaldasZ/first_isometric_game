from collections.abc import Callable

from client.config import FRIEND_COLOR
from client.core.unit import Unit
from client.story.conversations import (
    AITHRA, AITHRA_AFRAID, AITHRA_FOOD, AITHRA_LATER, AITHRA_NIGHT, AITHRA_RETURNED,
    AITHRA_SEES_SWORDS, AITHRA_TASK,
)
from client.ui.conversation_window import ConversationWindow
from client.world.character import Character
from client.world.cleanup import destroy_all
from shared.quests import Quest, can_talk
from shared.world import AITHRA_TILE

LOOKS_AT_SEA = (1, 1)


class Aithra:
    """The woman by the olive tree and the conversation with her. Every player talks to her separately."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        """on_talked is called when a conversation ends."""
        self.on_talked = on_talked
        self.unit = Unit(AITHRA_TILE, kind="aithra")
        self.unit.looks_toward = LOOKS_AT_SEA
        self.character = Character(self.unit, FRIEND_COLOR, name=AITHRA)
        self.character.refresh()
        self.window: ConversationWindow | None = None
        self.is_awaited = False  # the player clicked her and is on the way
        self.times_chatted = 0  # without any task
        self._player_hp = 0

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    def is_near(self, player: Unit) -> bool:
        return player.is_alive and can_talk(player.tile)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        """is_hunted means that a cyclops came for this player."""
        if self.is_talking and (not player or player.hp < self._player_hp):
            self.stop_talking()  # somebody attacks: no time for words
        if player:
            self._player_hp = player.hp
        if player and self.is_awaited and self.is_near(player) and not player.is_moving:
            self.talk(player, quest, is_hunted)
        self.character.refresh()

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        self.is_awaited = False
        if is_hunted:
            conversation = AITHRA_AFRAID
        elif quest.gets_more_food:
            conversation = AITHRA_FOOD
        elif quest.stage in ("growing", "warned", "returned"):
            chats = AITHRA_NIGHT if quest.is_night else AITHRA_LATER
            if quest.stage == "returned":
                chats = AITHRA_RETURNED + AITHRA_LATER[1:]  # she knows who sent the boars
            conversation = chats[self.times_chatted % len(chats)]
            self.times_chatted += 1
        elif quest.stage == "lifted" and player.weapon == "swords":
            conversation = AITHRA_SEES_SWORDS
        else:
            conversation = AITHRA_TASK[quest.stage]
        self.unit.look_at(player)
        player.look_at(self.unit)
        self.window = ConversationWindow(conversation, player.profile.name, self._finish)

    def _finish(self) -> None:
        self.stop_talking()
        self.on_talked()

    def stop_talking(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None
        self.unit.looks_toward = LOOKS_AT_SEA

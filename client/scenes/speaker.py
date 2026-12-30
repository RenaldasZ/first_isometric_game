"""Someone who stands in one place and talks with the players, for example Aithra. Every player talks separately."""
from collections.abc import Callable

from client.config import FRIEND_COLOR
from client.core.unit import Unit
from client.story.conversations import Conversation
from client.ui.conversation_window import ConversationWindow
from client.world.character import Character
from client.world.cleanup import destroy_all
from shared.quests import SPEAKERS, TALK_DISTANCE, Quest, SpeakerName
from shared.units import distance
from shared.world import Tile


class Speaker:
    turns_to_player = True

    def __init__(
        self, who: SpeakerName, name: str, looks_toward: tuple[float, float], on_talked: Callable[[], object],
        tile: Tile | None = None,
    ) -> None:
        """looks_toward: while nobody talks. on_talked is called when a conversation ends.
        tile: where they stand, if it is not the usual place.
        """
        self.who = who
        self.looks_toward = looks_toward
        self.on_talked = on_talked
        self.unit = Unit(tile or SPEAKERS[who][1], kind=who)
        self.unit.looks_toward = looks_toward
        self.character = Character(self.unit, FRIEND_COLOR, name=name)
        self.character.refresh()
        self.window: ConversationWindow | None = None
        self.is_awaited = False  # the player has clicked this person and is on the way
        self.times_chatted = 0  # without any task
        self.reach = TALK_DISTANCE
        self._player_hp = 0

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        """What to talk about now."""
        raise NotImplementedError

    def name_for(self, quest: Quest) -> str:
        """With whom the player can talk: the end of "kalbėtis su..."."""
        raise NotImplementedError

    @property
    def is_talking(self) -> bool:
        return self.window is not None

    def is_near(self, player: Unit) -> bool:
        return player.is_alive and distance(player.tile, self.unit.tile) <= self.reach

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        """is_hunted means that a cyclops came for this player."""
        if self.is_talking and (not player or player.hp < self._player_hp):
            self.stop_talking()  # somebody attacks: no time for words
        elif self.is_talking and distance(player.tile, self.unit.tile) > self.reach + 1:
            self.stop_talking()  # after a lost connection the player starts again in another place
        if player:
            self._player_hp = player.hp
        if player and self.is_awaited and self.is_near(player) and not player.is_moving:
            self.talk(player, quest, is_hunted)
        self.character.refresh()

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        self.is_awaited = False
        conversation = self.choose_words(player, quest, is_hunted)
        if self.turns_to_player:
            self.unit.look_at(player)
        player.look_at(self.unit)
        self.window = ConversationWindow(conversation, player.profile.name, self._finish)

    def chat(self, chats: tuple[Conversation, ...]) -> Conversation:
        """One of these, in turn."""
        self.times_chatted += 1
        return chats[(self.times_chatted - 1) % len(chats)]

    def press(self, key: str) -> None:
        """While somebody talks."""
        if self.window:
            self.window.press(key)

    def _finish(self) -> None:
        self.stop_talking()
        self.on_talked()

    def close_window(self) -> None:
        if self.window:
            destroy_all(self.window)
            self.window = None

    def stop_talking(self) -> None:
        self.close_window()
        self.unit.looks_toward = self.looks_toward

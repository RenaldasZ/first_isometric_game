from collections.abc import Callable

from ursina import Entity, Text, camera, color, window

from client.config import GOLD_COLOR
from client.story.conversations import HERO, Conversation

SIZE = (1.1, 0.20)
NEXT_KEYS = ("space", "enter", "e", "left mouse down")


class ConversationWindow(Entity):
    """Shows a conversation line by line at the bottom of the screen."""

    def __init__(
        self, conversation: Conversation, hero_name: str, on_end: Callable[[], None]
    ) -> None:
        super().__init__(parent=camera.ui, position=(0, window.bottom.y + 0.19, -3))
        self.conversation = conversation
        self.hero_name = hero_name
        self.on_end = on_end
        self.line_number = 0
        Entity(parent=self, model="quad", color=color.rgba(0.05, 0.04, 0.03, 0.97), scale=SIZE)
        left, top = -SIZE[0] / 2 + 0.03, SIZE[1] / 2 - 0.025
        self.speaker = Text("", parent=self, position=(left, top, -1), scale=1.1)
        self.words = Text("", parent=self, position=(left, top - 0.05, -1), scale=1.5)
        Text(
            "Tarpas arba pelė: toliau     Esc: baigti", parent=self, origin=(0.5, 0), scale=0.75,
            position=(SIZE[0] / 2 - 0.03, -SIZE[1] / 2 + 0.022, -1),
            color=color.rgba(0.80, 0.76, 0.68, 1),
        )
        self._show_line()

    def press(self, key: str) -> None:
        if key == "escape":
            self.on_end()
        elif key in NEXT_KEYS:
            self.line_number += 1
            if self.line_number < len(self.conversation):
                self._show_line()
            else:
                self.on_end()

    def _show_line(self) -> None:
        speaker, words = self.conversation[self.line_number]
        is_hero = speaker == HERO
        self.speaker.text = self.hero_name if is_hero else speaker
        self.speaker.color = color.white if is_hero else color.hex(GOLD_COLOR)
        self.words.text = words

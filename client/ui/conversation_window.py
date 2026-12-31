from collections.abc import Callable

from ursina import Entity, Text, camera, color, window

from client.config import GOLD_COLOR
from client.story.conversations import HERO, Conversation
from client.ui.frames import Frame
from client.ui.lettering import title_font, write_wrapped

WIDTH, HEIGHT = 1.2, 0.235  # there is room for two lines of words
MARGIN = 0.03
NEXT_KEYS = ("space", "enter", "e", "left mouse down")


class ConversationWindow(Entity):
    """Shows a conversation line by line at the bottom of the screen."""

    def __init__(
        self, conversation: Conversation, hero_name: str, on_end: Callable[[], None]
    ) -> None:
        super().__init__(parent=camera.ui, position=(0, window.bottom.y + 0.205, -3))
        self.conversation = conversation
        self.hero_name = hero_name
        self.on_end = on_end
        self.line_number = 0
        width = min(WIDTH, window.aspect_ratio - 0.04)  # a narrow window has less room
        Frame(self, (width, HEIGHT), fill=color.rgba(0.060, 0.045, 0.035, 0.95), line=0.003)
        left, top = -width / 2 + MARGIN, HEIGHT / 2 - 0.02
        self.words_width = width - 2 * MARGIN
        self.speaker = Text("", parent=self, position=(left, top, -1), scale=1.1)
        self.words = Text("", parent=self, position=(left, top - 0.05, -1), scale=1.45, line_height=1.05)
        Text(
            "Tarpas arba pelė: toliau     Esc: baigti", parent=self, origin=(0.5, 0), scale=0.75,
            position=(width / 2 - MARGIN, -HEIGHT / 2 + 0.022, -1),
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
        name = self.hero_name if is_hero else speaker
        self.speaker.font = title_font(name)
        self.speaker.text = name
        self.speaker.color = color.white if is_hero else color.hex(GOLD_COLOR)
        write_wrapped(self.words, words, self.words_width)

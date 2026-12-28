"""A line where the player types something."""
from collections.abc import Callable

import pyperclip
from ursina import Button, Entity, Text, color, held_keys

from client.config import GOLD_COLOR
from client.ui.lettering import TEXT_FONT, shrink_to_fit, title_font

WIDTH, HEIGHT = 0.70, 0.07
MARGIN = 0.02
LETTER_SIZE = 1.4
DOT = "•"


class TextField(Entity):
    def __init__(
        self, parent: Entity, x: float, y: float, longest: int, accepts: Callable[[str], bool],
        on_change: Callable[[str], None] | None = None, text: str = "",
        is_password: bool = False, is_hidden: bool = False, on_click: Callable[[], None] = lambda: None,
    ) -> None:
        """accepts tells which characters can be typed; x is the left edge."""
        super().__init__(parent=parent)
        self.typed = text
        self.longest = longest
        self.accepts = accepts
        self.on_change = on_change
        self.is_password = is_password
        self.is_hidden = is_hidden  # shows only dots
        self.is_active = True  # the one that gets the letters
        self.frame = Entity(
            parent=self, model="quad", color=color.hex(GOLD_COLOR), origin=(-0.5, 0),
            position=(x - 0.003, y, 0.1), scale=(WIDTH + 0.006, HEIGHT + 0.006), enabled=False,
        )
        Button(
            parent=self, position=(x + WIDTH / 2, y), scale=(WIDTH, HEIGHT), color=color.rgb(0.03, 0.025, 0.02),
            radius=0, on_click=on_click,
        )
        self.label = Text(parent=self, position=(x + MARGIN, y, -0.1), origin=(-0.5, 0), scale=LETTER_SIZE)
        self.show()

    def activate(self, is_active: bool) -> None:
        self.is_active = self.frame.enabled = is_active
        self.show()

    def text_input(self, character: str) -> None:
        """Ursina calls this for every typed character, Lithuanian letters too."""
        if self.is_active:
            self._add(character)

    def input(self, key: str) -> None:
        if not self.is_active:
            return
        if key in ("backspace", "backspace hold") and self.typed:
            self._change(self.typed[:-1])
        elif key == "v" and held_keys["control"]:
            self._add(pyperclip.paste().strip())

    def _add(self, text: str) -> None:
        good = "".join(character for character in text if self.accepts(character))
        if good and len(self.typed) < self.longest:
            self._change((self.typed + good)[:self.longest])

    def _change(self, text: str) -> None:
        self.typed = text
        self.show()
        if self.on_change:
            self.on_change(text)

    def show(self) -> None:
        shown = DOT * len(self.typed) if self.is_hidden else self.typed
        self.label.font = TEXT_FONT if self.is_password else title_font(shown)
        self.label.text = shown + ("|" if self.is_active else "")
        self.label.scale = LETTER_SIZE
        shrink_to_fit(self.label, WIDTH - 2 * MARGIN)

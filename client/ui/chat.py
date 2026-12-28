"""The corner with messages of players, and the line to write one."""
import time
from collections.abc import Callable, Iterable

from ursina import Entity, Text, camera, color, mouse, window

from client.config import GOLD_COLOR, OTHER_PLAYER_COLOR
from client.core.state import ChatMessage
from client.ui.lettering import write_wrapped
from client.ui.text_field import TextField
from client.world.cleanup import destroy_all, set_enabled
from shared.chat import MESSAGE_LENGTH, Patience, clean_message

WIDTH = 0.48
MARGIN = 0.012
FIELD_HEIGHT = 0.045
LETTER_SIZE = 0.95
BOTTOM = 0.075  # above the bottom of the window: the line with the keys is there
NARROW_BOTTOM = 0.175  # in a narrow window, the HP bar is there too
HP_LEFT = -0.38
CONVERSATION_BOTTOM = 0.335  # a conversation needs more room
SHOWN_FOR = 15.0  # seconds
MOST_NEW, MOST_WHILE_TYPING = 5, 8  # messages on the screen
GAP = 0.006


class _Row(Entity):
    """One message. Its bottom left corner is at the position of the row."""

    def __init__(self, parent: Entity, message: ChatMessage) -> None:
        super().__init__(parent=parent)
        name = f"{message.name}:"
        words = Text("", parent=self, scale=LETTER_SIZE, use_tags=False)
        write_wrapped(words, f"{name} {message.text}", WIDTH - 2 * MARGIN)
        self.height = words.height * LETTER_SIZE
        words.position = (MARGIN, self.height, -0.1)
        # The same name once more, in color, exactly over the first one.
        Text(
            words.text[:len(name)], parent=self, position=(MARGIN, self.height, -0.2), scale=LETTER_SIZE,
            color=color.hex(GOLD_COLOR if message.is_mine else OTHER_PLAYER_COLOR).tint(0.25), use_tags=False,
        )


class Chat(Entity):
    def __init__(self, on_send: Callable[[str], bool], draft: str = "") -> None:
        """on_send returns False when there is no connection."""
        super().__init__(parent=camera.ui)
        self.on_send = on_send
        self.draft = draft  # what was typed when something more important interrupted
        self.field: TextField | None = None
        self.note = Text("", parent=self, scale=0.85, color=color.rgba(1, 0.45, 0.35, 1))
        self._patience = Patience()
        self._rows: dict[ChatMessage, _Row] = {}
        self._back = Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45), origin=(-0.5, -0.5), z=1, enabled=False
        )

    @property
    def is_typing(self) -> bool:
        return self.field is not None

    @property
    def is_under_mouse(self) -> bool:
        return self.is_typing and mouse.hovered_entity is not None and mouse.hovered_entity.has_ancestor(self.field)

    def open(self) -> None:
        self.field = TextField(
            self, 0, FIELD_HEIGHT / 2, MESSAGE_LENGTH, str.isprintable, text=self.draft,
            size=(WIDTH, FIELD_HEIGHT), letter_size=LETTER_SIZE, follows_end=True,
        )
        self.field.activate(True)
        self.draft = ""

    def close(self, keeps_draft: bool = False) -> None:
        if self.field:
            self.draft = self.field.typed if keeps_draft else ""
            destroy_all(self.field)
            self.field = None
            self.note.text = ""

    def press(self, key: str) -> None:
        """A key while typing. The letters go straight to the field."""
        if key == "escape":
            self.close()
        elif key == "enter":
            self._send()

    def _send(self) -> None:
        text = clean_message(self.field.typed)
        if not text:
            self.close()
        elif not self._patience.allows(time.monotonic()):
            self.note.text = "Palauk akimirką, rašai per greitai."
        elif not self.on_send(text):
            self.note.text = "Nėra ryšio su serveriu."
        else:
            self.close()

    def refresh(self, messages: Iterable[ChatMessage], is_talking: bool) -> None:
        now = time.monotonic()
        if self.is_typing:
            shown = list(messages)[-MOST_WHILE_TYPING:]
        else:
            shown = [message for message in messages if now - message.time < SHOWN_FOR][-MOST_NEW:]
        for message in [message for message in self._rows if message not in shown]:
            destroy_all(self._rows.pop(message))

        left = window.left.x + 0.02
        bottom = BOTTOM if left + WIDTH < HP_LEFT else NARROW_BOTTOM
        self.position = (left, window.bottom.y + (CONVERSATION_BOTTOM if is_talking else bottom))
        y = FIELD_HEIGHT + GAP if self.is_typing else GAP
        self.note.position = (MARGIN, y + 0.022, -0.2)
        if self.note.text:
            y += 0.03
        start = y
        for message in reversed(shown):  # the newest one is the lowest
            row = self._rows.get(message)
            if not row:
                row = self._rows[message] = _Row(self, message)
            row.y = y
            y += row.height + GAP
        set_enabled(self._back, bool(shown) or bool(self.note.text))
        if self._back.enabled:
            bottom_y = FIELD_HEIGHT if self.is_typing else 0
            self._back.y = bottom_y
            self._back.scale = (WIDTH, max(y, start) + GAP - bottom_y)

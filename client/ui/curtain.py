from collections.abc import Callable

from ursina import Entity, Text, camera, clamp, color, time

from client.config import GOLD_COLOR
from client.ui.lettering import TITLE_FONT
from client.world.cleanup import destroy_all

FADE_TIME = 0.8  # seconds
DARK_TIME = 3.0
DARK_AFTER = 1.1  # times fade_time: a little later than it gets dark
SECOND_LINE_AFTER = 3.0  # seconds of darkness


class Curtain(Entity):
    """The screen goes dark, shows a line or two of the story and opens again."""

    def __init__(
        self, line: str, when_dark: Callable[[], None], second_line: str = "", fade_time: float = FADE_TIME,
        dark_time: float = DARK_TIME, when_opens: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent=camera.ui, z=-5)
        self.when_dark: Callable[[], None] | None = when_dark
        self.when_opens = when_opens
        self.fade_time, self.dark_time = fade_time, dark_time
        self.age = 0.0  # seconds
        self.darkness = Entity(parent=self, model="quad", color=color.black, scale=10, alpha=0)
        self.line = Text(line, parent=self, origin=(0, 0), z=-1, scale=1.8, font=TITLE_FONT)
        self.second_line = Text(
            second_line, parent=self, origin=(0, 0), position=(0, -0.09, -1), scale=1.2, font=TITLE_FONT,
            color=color.hex(GOLD_COLOR),
        )
        if second_line:
            self.line.y = 0.03
        self.line.alpha = self.second_line.alpha = 0

    def wait(self) -> None:
        """Stay dark for the whole dark_time from now on."""
        self.age = min(self.age, DARK_AFTER * self.fade_time)

    def update(self) -> None:
        self.age += min(time.dt, 0.1)  # a slow frame must not skip the darkness
        closing = self.age / self.fade_time
        opening = (2 * self.fade_time + self.dark_time - self.age) / self.fade_time
        self.darkness.alpha = clamp(min(closing, opening), 0, 1)
        self.line.alpha = clamp(min(closing, opening - 1), 0, 1)  # goes away before the picture comes back
        self.second_line.alpha = clamp(min(self.age - self.fade_time - SECOND_LINE_AFTER, opening - 1), 0, 1)

        if self.when_dark and closing > DARK_AFTER:
            when_dark, self.when_dark = self.when_dark, None
            when_dark()
        if self.when_opens and opening < 1:
            when_opens, self.when_opens = self.when_opens, None
            when_opens()
        if opening <= 0:
            destroy_all(self)

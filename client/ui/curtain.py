from collections.abc import Callable

from ursina import Entity, Text, camera, clamp, color, time

from client.ui.lettering import TITLE_FONT
from client.world.cleanup import destroy_all

FADE_TIME = 0.8  # seconds
DARK_TIME = 2.2


class Curtain(Entity):
    """The screen goes dark, shows a line of the story and opens again."""

    def __init__(self, line: str, when_dark: Callable[[], None]) -> None:
        super().__init__(parent=camera.ui, z=-5)
        self.when_dark: Callable[[], None] | None = when_dark
        self.age = 0.0  # seconds
        self.darkness = Entity(parent=self, model="quad", color=color.black, scale=10, alpha=0)
        self.line = Text(line, parent=self, origin=(0, 0), z=-1, scale=1.8, font=TITLE_FONT)
        self.line.alpha = 0

    def update(self) -> None:
        self.age += min(time.dt, 0.1)  # a slow frame must not skip the darkness
        closing = self.age / FADE_TIME
        opening = (2 * FADE_TIME + DARK_TIME - self.age) / FADE_TIME
        self.darkness.alpha = self.line.alpha = clamp(min(closing, opening), 0, 1)

        if self.when_dark and closing > 1.1:
            when_dark, self.when_dark = self.when_dark, None
            when_dark()
        if opening <= 0:
            destroy_all(self)

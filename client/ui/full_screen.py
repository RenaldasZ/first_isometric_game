"""F11 or Alt+Enter makes the game as big as the screen, and the same again puts it back into its window."""
import builtins

from panda3d.core import WindowProperties
from ursina import Entity, held_keys, window

# One row of pixels below the screen. When a window covers exactly the whole screen, the graphics card may show it
# directly, without Windows. Then client/core/pace.py waits for the wrong thing, and the picture tears while it moves.
EXTRA_HEIGHT = 1


class FullScreen(Entity):
    """It is a window without a frame, so other programs can be opened over it as usual (Alt+Tab).

    Create it before everything else that listens to keys: Alt+Enter must not also be an Enter for them.
    On some keyboards F11 does something else, for example shows the desktop, so there are two ways.
    """

    def __init__(self) -> None:
        super().__init__(eternal=True)
        window.input_entity.enabled = False  # Ursina has its own F11, which leaves the frame, and keys for programmers
        self._before: tuple[int, int, int, int] | None = None  # the usual window: x, y, width, height

    def input(self, key: str) -> bool:
        """True = nobody else gets this key."""
        is_alt_enter = key == "enter" and (held_keys["left alt"] or held_keys["alt"])
        if key != "f11" and not is_alt_enter:
            return False
        self._switch()
        return True

    def _switch(self) -> None:
        if self._before:
            self._place(*self._before, has_frame=True)
            self._before = None
        else:
            now = builtins.base.win.getProperties()
            self._before = (now.getXOrigin(), now.getYOrigin(), now.getXSize(), now.getYSize())
            self._place(*self._screen(), has_frame=False)

    def _screen(self) -> tuple[int, int, int, int]:
        """The one where the middle of the window is."""
        x, y, width, height = self._before
        middle_x, middle_y = x + width / 2, y + height / 2
        screen = next(
            (m for m in window.monitors if m.x <= middle_x < m.x + m.width and m.y <= middle_y < m.y + m.height),
            window.main_monitor,
        )
        return screen.x, screen.y, screen.width, screen.height + EXTRA_HEIGHT

    @staticmethod
    def _place(x: int, y: int, width: int, height: int, has_frame: bool) -> None:
        wanted = WindowProperties()
        wanted.setUndecorated(not has_frame)
        wanted.setOrigin(x, y)
        wanted.setSize(width, height)
        builtins.base.win.requestProperties(wanted)

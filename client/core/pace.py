"""Keeps the time between frames even, so nothing jerks while it moves."""
import ctypes
import gc
import sys

from panda3d.core import loadPrcFileData

IS_WINDOWS = sys.platform == "win32"
AFTER_DRAWING = 55  # Panda draws the frame at 50


def prepare_pace() -> None:
    """Call before the window opens.

    The usual waiting for the screen (vsync) is uneven in a window on Windows: about once a second
    one frame takes twice as long and the next one almost no time. So we wait for Windows ourselves.
    """
    if IS_WINDOWS:
        loadPrcFileData("", "sync-video 0\nauto-flip 1")


def keep_pace(app) -> None:
    """Call when the window is open."""
    if IS_WINDOWS:
        app.taskMgr.add(_wait_for_screen, "wait for screen", sort=AFTER_DRAWING)


def forget_building() -> None:
    """Call it in the dark, after a part of the world is made.

    Python looks through all objects from time to time to find those that nobody needs. The world has more than half
    a million of them, and the picture stopped for 0.2 seconds. The world stays anyway, so Python may skip it.
    """
    gc.collect()
    gc.freeze()


def _wait_for_screen(task):
    ctypes.windll.dwmapi.DwmFlush()  # returns when Windows has shown the next picture
    return task.cont

"""Entering the game from the list of characters.

Every place but the island takes some seconds to make. It happens in the dark and before the server hears about the player:
the window does not freeze, and no wolf can bite somebody who sees nothing yet.
"""
from collections.abc import Callable

from client.ui.curtain import Curtain
from client.world.cleanup import destroy_all
from shared.world import PlaceName

WORDS: dict[PlaceName, str] = {
    "island": "Ruošiama sala", "forest": "Ruošiamas miškas", "cave": "Ruošiama ola", "crete": "Ruošiama Kreta", "throne": "Ruošiama salė",
    "yard": "Ruošiamas rūmų kiemas", "seabed": "Ruošiamas jūros dugnas", "labyrinth": "Ruošiamas labirintas",
}
FADE_TIME = 0.4  # seconds
DARK_TIME = 0.6  # seconds after everything is ready, for the answer of the server


class Entrance:
    def __init__(self, prepare: Callable[[PlaceName], bool]) -> None:
        """prepare makes one more part of a place, and says if it is ready."""
        self.prepare = prepare
        self._curtain: Curtain | None = None
        self._place: PlaceName = "island"
        self._on_ready: Callable[[], object] | None = None
        self._is_dark = False
        self._parts_made = 0

    @property
    def is_under_way(self) -> bool:
        return self._curtain is not None

    def begin(self, place: PlaceName, on_ready: Callable[[], object]) -> None:
        self._place, self._on_ready = place, on_ready
        self._is_dark, self._parts_made = False, 0
        self._curtain = Curtain(
            WORDS[place], when_dark=self._start, fade_time=FADE_TIME, dark_time=DARK_TIME, when_opens=self._forget,
        )

    def refresh(self) -> None:
        if not self._is_dark or not self._on_ready:
            return
        self._curtain.wait()
        if self.prepare(self._place):
            on_ready, self._on_ready = self._on_ready, None
            on_ready()
        else:
            self._parts_made += 1
            self._curtain.line.text = WORDS[self._place] + "." * (self._parts_made % 4)

    def _start(self) -> None:
        self._is_dark = True

    def _forget(self) -> None:
        self._curtain = self._on_ready = None

    def stop(self) -> None:
        if self._curtain:
            destroy_all(self._curtain)
        self._forget()

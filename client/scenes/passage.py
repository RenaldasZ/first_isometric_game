"""Going to another place. The screen goes dark, and when it opens, the player is there."""
import time
from collections.abc import Callable

from client.core.unit import Unit
from client.ui.curtain import Curtain
from client.world.cleanup import destroy_all
from shared.places import Place
from shared.quests import Quest
from shared.world import PlaceName, Tile

ASK_AGAIN_AFTER = 1.0  # seconds, if the server has not answered


class Passage:
    """What is the same for a boat and for a door."""

    dark_time = 3.0  # seconds
    key_hint: dict[PlaceName, str] = {}  # where it goes: what the key does
    words: dict[PlaceName, str] = {}  # what is written in the dark

    def __init__(self, on_leave: Callable[[], object], prepare: Callable[[PlaceName], bool]) -> None:
        """on_leave asks the server to take the player to the other place.
        prepare is called in the dark until it says that the other place is ready.
        """
        self.on_leave, self.prepare = on_leave, prepare
        self.is_awaited = False  # the player clicked it and is on the way
        self._goal: PlaceName | None = None
        self._asks_at: float | None = None  # None until it is dark
        self._curtain: Curtain | None = None

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        """And may the player go?"""
        raise NotImplementedError

    def leads_to(self, place: Place, quest: Quest) -> PlaceName:
        raise NotImplementedError

    def tile_of(self, place: Place) -> Tile:
        """Where to go to use it."""
        raise NotImplementedError

    @property
    def is_under_way(self) -> bool:
        return self._curtain is not None

    def hint(self, place: Place, quest: Quest) -> str:
        return self.key_hint[self.leads_to(place, quest)]

    def refresh(self, player: Unit | None, place: Place, quest: Quest) -> None:
        if self.is_awaited and player and self.is_near(player, place, quest) and not player.is_moving:
            self._set_off(self.leads_to(place, quest))
        is_dark = self._asks_at is not None
        if is_dark and quest.place != self._goal and time.monotonic() >= self._asks_at:
            if self.prepare(self._goal):
                self.on_leave()
                self._asks_at = time.monotonic() + ASK_AGAIN_AFTER
            else:
                self._curtain.wait()

    def _set_off(self, goal: PlaceName) -> None:
        self.is_awaited = False
        self._goal = goal
        self._curtain = Curtain(self.words.get(goal, ""), when_dark=self._ask, dark_time=self.dark_time, when_opens=self._arrive)

    def _ask(self) -> None:
        self._asks_at = 0.0

    def _arrive(self) -> None:
        """If the server has not answered, the player is still in the same place."""
        self._curtain = self._asks_at = None

    def stop(self) -> None:
        if self._curtain:
            destroy_all(self._curtain)
        self.is_awaited = False
        self._arrive()

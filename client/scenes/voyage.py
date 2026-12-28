"""Sailing between the island and the forest. The screen goes dark, and when it opens, the player is on the other shore."""
import time
from collections.abc import Callable

from client.core.unit import Unit
from client.ui.curtain import Curtain
from client.world.cleanup import destroy_all
from shared.places import Place, other_side
from shared.quests import Quest
from shared.world import PlaceName, Tile

DARK_TIME = 3.0  # seconds
ASK_AGAIN_AFTER = 1.0  # seconds, if the server has not answered
WORDS: dict[PlaceName, str] = {"forest": "Valtis plaukia į mišką...", "island": "Valtis plaukia į salą..."}


class Voyage:
    def __init__(self, on_sail: Callable[[], object], prepare: Callable[[PlaceName], bool]) -> None:
        """on_sail asks the server to take the player to the other place.
        prepare is called in the dark until it says that the other shore is ready.
        """
        self.on_sail, self.prepare = on_sail, prepare
        self.is_awaited = False  # the player clicked the boat and is on the way
        self._goal: PlaceName | None = None
        self._asks_at: float | None = None  # None until it is dark
        self._curtain: Curtain | None = None

    @property
    def is_sailing(self) -> bool:
        return self._curtain is not None

    @staticmethod
    def is_near(player: Unit, place: Place, quest: Quest) -> bool:
        return quest.can_sail and place.is_by_boat(player.tile)

    @staticmethod
    def hint(place: Place) -> str:
        return "E: plaukti į mišką" if other_side(place.name) == "forest" else "E: plaukti į salą"

    @staticmethod
    def middle_of_boat(place: Place) -> Tile:
        x, y, width, height = place.boat
        return x + width // 2, y + height // 2

    def refresh(self, player: Unit | None, place: Place, quest: Quest) -> None:
        if self.is_awaited and player and self.is_near(player, place, quest) and not player.is_moving:
            self._cast_off(other_side(place.name))
        is_dark = self._asks_at is not None
        if is_dark and quest.place != self._goal and time.monotonic() >= self._asks_at and self.prepare(self._goal):
            self.on_sail()
            self._asks_at = time.monotonic() + ASK_AGAIN_AFTER

    def _cast_off(self, goal: PlaceName) -> None:
        self.is_awaited = False
        self._goal = goal
        self._curtain = Curtain(WORDS[goal], when_dark=self._ask, dark_time=DARK_TIME, when_opens=self._land)

    def _ask(self) -> None:
        self._asks_at = 0.0

    def _land(self) -> None:
        """If the server has not answered, the player is still on the same shore."""
        self._curtain = self._asks_at = None

    def stop(self) -> None:
        if self._curtain:
            destroy_all(self._curtain)
        self.is_awaited = False
        self._land()

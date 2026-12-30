"""The end of the second chapter: the player and Icarus sail away in the boat with the sail of Polyphemus."""
import time
from collections.abc import Callable
from math import atan2, degrees, sin

from ursina import Vec3

from client.core.unit import Unit
from client.story.conversations import SECOND_CHAPTER_ENDS
from client.ui.curtain import Curtain
from client.world.boat import DRAFT
from client.world.character import Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.forest import Forest
from client.world.sounds import sounds
from client.world.terrain import WATER_LEVEL
from shared.forest import FOREST_BOAT
from shared.places import Place
from shared.quests import Quest
from shared.world import PlaceName, Tile

BOARDS_IN, BOARDED_FOR = 0.7, 0.5  # seconds: it gets dark, and they get into the boat
ENDS_IN, ENDS_FOR = 2.6, 6.5  # the same for the end of the chapter
SAILS_FOR = 9.0  # seconds until it begins to get dark
SAILS_FROM = 3.4, -0.6  # x and y on the map: here the water is deep enough
SAILS_TOWARD = -1.0, -0.42
SPEED, SPEEDS_UP_FOR = 1.25, 4.0  # tiles per second, seconds
CAMERA_STAYS = 0.35  # how much of the way the camera does not go
ASKS_AGAIN_AFTER = 1.0  # seconds, if the server has not answered
# Their places in the boat, seen from its middle: to the side, up, and toward the front.
PLAYER_STANDS, ICARUS_SITS = Vec3(0.10, 0.15, -0.30), Vec3(0.0, 0.40, -0.98)


class Departure:
    def __init__(self, on_depart: Callable[[], object], prepare: Callable[[PlaceName], bool]) -> None:
        """on_depart tells the server that this player has sailed away.
        prepare is called in the dark until it says that Crete is ready.
        """
        self.on_depart, self.prepare = on_depart, prepare
        self.is_awaited = False  # the player has clicked the boat and is on the way
        self.is_sailing = False  # both are in the boat
        self._curtain: Curtain | None = None
        self._cast_off_at: float | None = None
        self._asks_at: float | None = None
        self._home: tuple[Vec3, Vec3] | None = None  # where the boat lay, and how it was turned

    @property
    def is_under_way(self) -> bool:
        return self._curtain is not None or self.is_sailing

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        """And may they sail?"""
        return quest.can_depart and place.is_by_boat(player.tile)

    @staticmethod
    def tile() -> Tile:
        x, y, width, height = FOREST_BOAT
        return x + width // 2, y + height // 2

    def refresh(self, player: Unit | None, place: Place, quest: Quest, forest: Forest) -> None:
        """Call it in every frame in the forest."""
        forest.boat.show_sail(self.is_sailing or quest.has_departed)
        if self.is_awaited and player and self.is_near(player, place, quest) and not player.is_moving:
            self.is_awaited = False
            self._curtain = Curtain(
                "", when_dark=lambda: self._board(forest), fade_time=BOARDS_IN, dark_time=BOARDED_FOR, when_opens=self._cast_off,
            )
        if self.is_sailing:
            self._sail(forest)
        if self._asks_at is not None and quest.can_depart and time.monotonic() >= self._asks_at:
            if self.prepare("crete"):
                self.on_depart()
                self._asks_at = time.monotonic() + ASKS_AGAIN_AFTER
            else:
                self._curtain.wait()

    def _board(self, forest: Forest) -> None:
        self._home = Vec3(forest.boat.position), Vec3(forest.boat.rotation)
        self.is_sailing = True

    def _cast_off(self) -> None:
        self._curtain = None
        self._cast_off_at = time.monotonic()
        sounds.play("wade", Vec3(SAILS_FROM[0], 0, -SAILS_FROM[1]), loudness=0.3)

    def _sail(self, forest: Forest) -> None:
        seconds = 0.0 if self._cast_off_at is None else time.monotonic() - self._cast_off_at
        # It speeds up evenly, and then keeps its speed.
        gone = SPEED * (seconds * seconds / (2 * SPEEDS_UP_FOR) if seconds < SPEEDS_UP_FOR else seconds - SPEEDS_UP_FOR / 2)
        x, y = (start + way * gone for start, way in zip(SAILS_FROM, SAILS_TOWARD))
        now, boat = time.monotonic(), forest.boat
        boat.position = Vec3(x, WATER_LEVEL - DRAFT + 0.035 * sin(now * 1.3), -y)
        boat.rotation = Vec3(2.2 * sin(now * 1.1 + 1), degrees(atan2(SAILS_TOWARD[0], -SAILS_TOWARD[1])), 3.0 * sin(now * 0.9))
        boat.sail.blow(now)
        if seconds >= SAILS_FOR and not self._curtain:
            self._curtain = Curtain(
                SECOND_CHAPTER_ENDS, when_dark=lambda: self._land(forest), fade_time=ENDS_IN, dark_time=ENDS_FOR, when_opens=self._finish,
            )

    def _land(self, forest: Forest) -> None:
        """In the dark the forest becomes as it was, for whoever comes back to it."""
        self._bring_boat_home(forest)
        self._asks_at = 0.0

    def _bring_boat_home(self, forest: Forest) -> None:
        self.is_sailing, self._cast_off_at = False, None
        if self._home:
            forest.boat.position, forest.boat.rotation = self._home
            self._home = None

    def _finish(self) -> None:
        """If the server has not answered, they may sail once more."""
        self._curtain = self._asks_at = None

    def seat(self, forest: Forest, player: Character | None, icarus: Character) -> None:
        """Call it after the figures have moved: the boat carries them."""
        if not self.is_sailing:
            return
        for figure, place in ((player, PLAYER_STANDS), (icarus, ICARUS_SITS)):
            if figure:
                figure.position = Vec3(*forest.boat.getParent().getRelativePoint(forest.boat, place))
                figure.rotation = Vec3(forest.boat.rotation)
                set_enabled(figure.ring, False)

    def seen_place(self, forest: Forest) -> Vec3 | None:
        """The trees must not hide it."""
        return forest.boat.position + Vec3(0, 1.2, 0) if self.is_sailing else None

    def looks_at(self, forest: Forest) -> tuple[float, float]:
        """The camera stays behind a little, so the boat goes away."""
        boat = forest.boat
        return (
            boat.x + (SAILS_FROM[0] - boat.x) * CAMERA_STAYS - 0.6,
            -boat.z + (SAILS_FROM[1] + boat.z) * CAMERA_STAYS - 0.6,
        )

    def stop(self, forest: Forest | None) -> None:
        if self._curtain:
            destroy_all(self._curtain)
        if forest:
            self._bring_boat_home(forest)
        self.is_awaited = False
        self._finish()

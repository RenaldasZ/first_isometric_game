"""Going down to the bottom of the sea and coming up again.

The player walks into the water until it closes over the head. Then it gets dark, and the player sinks slowly to the sand.
Only their own screen shows that; the others see how they disappear.
"""
import time
from math import sin

from ursina import Vec3, clamp

from client.core.unit import Unit
from client.scenes.passage import Passage
from client.world.character import Character
from client.world.crete_ground import crete_height
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.crete import SHORE
from shared.places import Place
from shared.quests import Quest
from shared.world import PlaceName, Tile

INTO_WATER, OUT_OF_WATER = 3.5, 3.6  # seconds
WADES, WADES_DEEP = 1.9, 1.15  # tiles per second on the shore, and when the water reaches the chest
SINKS, SINKS_FROM = 4.2, 5.2  # seconds, tiles
RISES, RISES_TO = 2.6, 5.5
DARK_BEFORE = 0.8  # seconds: the curtain begins to close so long before the end
SPLASHES_AT = 0.45, 1.5, 2.5  # seconds
FARTHEST = 5.0  # tiles from the shore, where the player comes up


class Dive(Passage):
    dark_time = 1.2
    key_hint = {"seabed": "E: nerti į jūrą", "crete": "E: išnirti į krantą"}

    def __init__(self, on_leave, prepare) -> None:
        super().__init__(on_leave, prepare)
        self._left_at: float | None = None  # when the player began to go away
        self._came_at: float | None = None  # and when the new place was seen
        self._place: PlaceName = "crete"
        self._splashes = 0

    # --- When the player may go ---

    def is_open(self, place: Place, quest: Quest) -> bool:
        return place.dive is not None and quest.after_diving(place.dive.leads_to) != quest

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        return self.is_open(place, quest) and place.is_by_dive(player.tile)

    def leads_to(self, player: Unit, place: Place, quest: Quest) -> PlaceName:
        return place.dive.leads_to

    def tile_of(self, place: Place) -> Tile:
        return place.dive.tile

    @property
    def is_under_way(self) -> bool:
        return self._left_at is not None or self._came_at is not None or super().is_under_way

    @property
    def shows_depth(self) -> bool:
        """The player sinks, and the camera shows everything around."""
        return self._place == "seabed" and self._goal == "seabed" and self.is_under_way

    # --- One after another: away, darkness, and into the other place ---

    def _set_off(self, goal: PlaceName) -> None:
        self.is_awaited = False
        self._goal, self._left_at, self._splashes = goal, time.monotonic(), 0

    def refresh(self, player: Unit | None, place: Place, quest: Quest) -> None:
        self._place = place.name
        if self._left_at is not None and not self._curtain:
            lasts = INTO_WATER if self._goal == "seabed" else RISES
            if time.monotonic() >= self._left_at + lasts - DARK_BEFORE:
                super()._set_off(self._goal)
        super().refresh(player, place, quest)

    def _arrive(self) -> None:
        """If the server has not answered, the player simply stands where they were."""
        super()._arrive()
        self._left_at, self._splashes = None, 0
        self._came_at = time.monotonic() if self._place == self._goal else None

    def stop(self) -> None:
        super().stop()
        self._left_at = self._came_at = None

    # --- What the body does ---

    def move(self, character: Character) -> None:
        """Call it in every frame for the player, before the figure is refreshed."""
        if not self.is_under_way:
            return
        now = time.monotonic()
        has_come = self._place == self._goal and self._curtain is not None or self._came_at is not None
        if has_come:
            seconds = 0.0 if self._came_at is None else now - self._came_at
            is_over = self._sink(character, seconds) if self._place == "seabed" else self._come_ashore(character, seconds)
            if is_over:
                self._came_at = self._goal = None
                character.castaway.drift = Vec3(0, 0, 0)
                character.led_pace = None
        elif self._left_at is not None:
            (self._wade_in if self._goal == "seabed" else self._rise)(character, now - self._left_at)

    def _wade_in(self, character: Character, seconds: float) -> None:
        character.unit.looks_toward = (0, 1)
        slows = INTO_WATER * 0.55
        gone = WADES * seconds - (WADES - WADES_DEEP) * min(seconds, slows) ** 2 / (2 * slows) - (WADES - WADES_DEEP) * max(seconds - slows, 0)
        self._walk(character, gone, WADES + (WADES_DEEP - WADES) * min(seconds / slows, 1))
        self._splash(character, seconds)

    def _come_ashore(self, character: Character, seconds: float) -> bool:
        character.unit.looks_toward = (0, -1)
        part = clamp(seconds / OUT_OF_WATER, 0, 1)
        # Slowly at first, because the water holds the legs, and slowly again at the end.
        gone = 0.35 * part + 0.65 * part * part * (3 - 2 * part)
        self._walk(character, FARTHEST * (1 - gone), FARTHEST / OUT_OF_WATER * (0.35 + 3.9 * part * (1 - part)))
        self._splash(character, seconds)
        return seconds >= OUT_OF_WATER

    @staticmethod
    def _walk(character: Character, away: float, speed: float) -> None:
        """away: tiles from the tile where the player really stands, toward the sea."""
        here = to_3d(*character.unit.position)
        character.castaway.drift = Vec3(0, crete_height(here.x, here.z - away) - here.y, -away)
        character.led_pace = speed / character.unit.stats.speed

    def _splash(self, character: Character, seconds: float) -> None:
        if self._splashes < len(SPLASHES_AT) and seconds >= SPLASHES_AT[self._splashes]:
            self._splashes += 1
            place = character.unit.position
            if place[1] - character.castaway.drift.z > SHORE - 1:
                sounds.play("wade", to_3d(*place), loudness=0.30, pitch=1.25)

    def _sink(self, character: Character, seconds: float) -> bool:
        """Slower and slower, like a leaf. The feet meet the sand first."""
        part = clamp(seconds / SINKS, 0, 1)
        self._float(character, SINKS_FROM * (1 - part) ** 1.7, clamp((1 - part) * 3.5, 0, 1), seconds)
        return part >= 1

    def _rise(self, character: Character, seconds: float) -> None:
        part = clamp(seconds / RISES, 0, 1)
        self._float(character, RISES_TO * part ** 1.9, clamp(part * 3.5, 0, 1), seconds)

    @staticmethod
    def _float(character: Character, height: float, amount: float, seconds: float) -> None:
        sway = 0.10 * amount
        character.castaway.drift = Vec3(sin(seconds * 1.3) * sway, height, sin(seconds * 0.9 + 1) * sway)


def is_over_deep(tile: Tile | None, place: Place) -> bool:
    """Is it the water before the place where players dive? The mouse may click there."""
    return tile is not None and place.name == "crete" and tile[1] >= SHORE and abs(tile[0] - place.dive.tile[0]) <= 3


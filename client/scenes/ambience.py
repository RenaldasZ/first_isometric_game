"""The sounds of the place itself: waves, birds, crickets, the campfire and the storm; in the forest also a stream."""
import random
from math import sqrt

from ursina import Vec3, time

from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.bull_yard import FIRES as YARD_FIRES
from shared.cave import CENTER, EMBERS, HALF_LENGTH, OPENING_Y
from shared.crete import FIRES
from shared.crete import SHORE as CRETE_SHORE
from shared.forest import SHORE, WOLF_DEN, distance_to_stream
from shared.throne_hall import BRAZIERS, HALL
from shared.units import distance
from shared.world import FIRE_TILE, GRID_HEIGHT, GRID_WIDTH, Tile

INLAND_WAVES = 0.30  # how loud the sea is in the middle of the island; 1 = on the shore
SEA_HEARD_IN_FOREST = 14.0  # tiles from the shore
STREAM_HEARD = 11.0  # tiles
BIRDS_BY_THE_SEA = 0.35  # how loud they are on the shore; 1 = among the trees
FOREST_LOOPS, ISLAND_LOOPS = ("forest_birds", "stream", "bees"), ("fire", "storm", "night")
FIRE_HEARD = 9.0  # tiles
BOWL_LOUD = 0.45  # 1 = as loud as the campfire on the island
WAVES_ON_HILL, SEA_HEARD_ON_CRETE = 0.16, 20.0  # how loud the sea is by the palace, and how many tiles away it becomes so
WAVES_IN_HALL = 0.10  # through the windows
WAVES_IN_YARD, GULLS_OVER_YARD = 0.13, (0.15, 0.4)  # the sea is behind the palace
TORCH_LOUD, STONE_HUMS = 0.22, 0.20
EMBERS_LOUD = 0.6  # 1 = as loud as the campfire on the island
BIRDS_IN_CAVE, BIRDS_HEARD = 0.35, 9.0  # how loud they are right by the opening, and from how far they are heard, in tiles
SQUARE_ROOT_OF_2 = sqrt(2)  # x + y grows so many times faster than the distance from a slanting shore
GULLS_PAUSE = (14.0, 40.0)  # seconds
OWL_PAUSE = (9.0, 26.0)
FIRST_HOWL, HOWLS_PAUSE = 2.5, (22.0, 45.0)  # seconds
BIRDS_HIDE = 0.2  # they are silent in a stronger storm than this
GULLS_SLEEP, OWL_WAKES = 0.4, 0.7  # parts of the evening


class Ambience:
    def __init__(self) -> None:
        self.next_bird_in = 5.0
        self.next_howl_in = FIRST_HOWL

    def refresh_forest(self, place: Vec3, are_wolves_unknown: bool) -> None:
        """The sea stays behind the trees, and birds sing among them.

        are_wolves_unknown: it is time to ask Heracles who howls there. Later the wolves of the pack howl themselves.
        """
        self.next_howl_in = self.next_howl_in - time.dt if are_wolves_unknown else FIRST_HOWL
        if self.next_howl_in <= 0:
            self.next_howl_in = random.uniform(*HOWLS_PAUSE)
            sounds.play("howl", to_3d(*WOLF_DEN))
        from_shore = max(place.x - place.z - SHORE, 0) / SQUARE_ROOT_OF_2
        sea = max(1 - from_shore / SEA_HEARD_IN_FOREST, 0)
        sounds.keep_playing("waves", sea ** 1.5)
        sounds.keep_playing("forest_birds", 1 - (1 - BIRDS_BY_THE_SEA) * sea)
        sounds.keep_playing("stream", max(1 - distance_to_stream(place.x, -place.z) / STREAM_HEARD, 0) ** 2)
        for name in (*ISLAND_LOOPS, "deep"):
            sounds.keep_playing(name, 0)

    def refresh_cave(self, place: Vec3, dusk: float) -> None:
        """It is quiet there: only the fire crackles, and in the day birds are heard through the opening."""
        self._keep_only("fire", "forest_birds")
        here = place.x, -place.z
        fire, opening = (EMBERS[0] + EMBERS[2] / 2, EMBERS[1] + EMBERS[3] / 2), (CENTER[0] - HALF_LENGTH, OPENING_Y)
        sounds.keep_playing("fire", EMBERS_LOUD * max(1 - distance(here, fire) / FIRE_HEARD, 0) ** 1.5)
        sounds.keep_playing("forest_birds", (1 - dusk) * BIRDS_IN_CAVE * max(1 - distance(here, opening) / BIRDS_HEARD, 0) ** 1.5)

    def refresh_crete(self, place: Vec3) -> None:
        """An evening by the sea. Farther up the hill the waves are quiet."""
        self._keep_only("waves", "fire")
        away = max(CRETE_SHORE + place.z, 0) / SEA_HEARD_ON_CRETE
        sounds.keep_playing("waves", WAVES_ON_HILL + (1 - WAVES_ON_HILL) * max(1 - away, 0) ** 1.5)
        self._sound_bowls(place, FIRES)
        self.next_bird_in -= time.dt
        if self.next_bird_in <= 0:
            self.next_bird_in = random.uniform(*GULLS_PAUSE)
            sounds.play("gulls", loudness=random.uniform(0.25, 0.7) * max(1 - away, 0.2))

    def refresh_hall(self, place: Vec3) -> None:
        self._keep_only("waves", "fire")
        sounds.keep_playing("waves", WAVES_IN_HALL * max(1 - (place.x - HALL[0]) / HALL[2], 0.3))
        self._sound_bowls(place, BRAZIERS)

    def refresh_yard(self, place: Vec3) -> None:
        self._keep_only("waves", "fire")
        sounds.keep_playing("waves", WAVES_IN_YARD)
        self._sound_bowls(place, YARD_FIRES)
        self.next_bird_in -= time.dt
        if self.next_bird_in <= 0:
            self.next_bird_in = random.uniform(*GULLS_PAUSE)
            sounds.play("gulls", loudness=random.uniform(*GULLS_OVER_YARD))

    def refresh_labyrinth(self) -> None:
        """Only the torch crackles, and the stone hums very quietly."""
        self._keep_only("fire", "deep")
        sounds.keep_playing("fire", TORCH_LOUD)
        sounds.keep_playing("deep", STONE_HUMS)

    def refresh_seabed(self) -> None:
        """Down there everything is dull and far away."""
        self._keep_only("deep")
        sounds.keep_playing("deep", 1.0)

    @staticmethod
    def _keep_only(*names: str) -> None:
        for name in (*FOREST_LOOPS, *ISLAND_LOOPS, "waves", "deep"):
            if name not in names:
                sounds.keep_playing(name, 0)

    @staticmethod
    def _sound_bowls(place: Vec3, tiles: tuple[Tile, ...]) -> None:
        near = min(distance((place.x, -place.z), (x + 0.5, y + 0.5)) for x, y in tiles)
        sounds.keep_playing("fire", BOWL_LOUD * max(1 - near / FIRE_HEARD, 0) ** 1.5)

    def refresh_island(self, place: Vec3, storm: float, night: float, hush: float, burning: float) -> None:
        """place: what the camera looks at. storm: its strength, night: how dark it is, hush: before the big wave,
        burning: the campfire. All of them go from 0 to 1.
        """
        for name in (*FOREST_LOOPS, "deep"):
            sounds.keep_playing(name, 0)
        x, y = place.x, -place.z
        from_shore = max(min(x, GRID_WIDTH - x, y, GRID_HEIGHT - y), 0) / (min(GRID_WIDTH, GRID_HEIGHT) / 2)
        sounds.keep_playing("waves", (INLAND_WAVES + (1 - INLAND_WAVES) * (1 - from_shore) ** 2) * (1 - hush))
        fire = to_3d(*FIRE_TILE)
        sounds.keep_playing("fire", max(1 - distance((place.x, place.z), (fire.x, fire.z)) / FIRE_HEARD, 0) ** 1.5 * burning)
        sounds.keep_playing("storm", storm)
        sounds.keep_playing("night", max(night * 2 - 1, 0) * (1 - storm) * (1 - hush) * from_shore ** 0.5)  # they sit in the grass

        self.next_bird_in -= time.dt
        if self.next_bird_in <= 0:
            self.next_bird_in = random.uniform(*(OWL_PAUSE if night > GULLS_SLEEP else GULLS_PAUSE))
            bird = "gulls" if night < GULLS_SLEEP else "owl" if night > OWL_WAKES else None
            if bird and storm < BIRDS_HIDE and not hush:
                sounds.play(bird, loudness=random.uniform(0.4, 1.0))

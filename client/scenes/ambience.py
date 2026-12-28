"""The sounds of the island itself: waves, birds, crickets, the campfire and the storm."""
import random

from ursina import Vec3, time

from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.units import distance
from shared.world import FIRE_TILE, GRID_HEIGHT, GRID_WIDTH

INLAND_WAVES = 0.30  # how loud the sea is in the middle of the island; 1 = on the shore
FIRE_HEARD = 9.0  # tiles
GULLS_PAUSE = (14.0, 40.0)  # seconds
OWL_PAUSE = (9.0, 26.0)
BIRDS_HIDE = 0.2  # they are silent in a stronger storm than this
GULLS_SLEEP, OWL_WAKES = 0.4, 0.7  # parts of the evening


class Ambience:
    def __init__(self) -> None:
        self.next_bird_in = 5.0

    def refresh(self, place: Vec3, storm: float, night: float, hush: float, burning: float) -> None:
        """place: what the camera looks at. storm: its strength, night: how dark it is, hush: before the big wave,
        burning: the campfire. All of them go from 0 to 1.
        """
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

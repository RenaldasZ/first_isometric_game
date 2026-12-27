"""The sounds of the island itself: waves, gulls, the campfire and the storm."""
import random

from ursina import Vec3, time

from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.units import distance
from shared.world import FIRE_TILE, GRID_HEIGHT, GRID_WIDTH

INLAND_WAVES = 0.30  # how loud the sea is in the middle of the island; 1 = on the shore
FIRE_HEARD = 9.0  # tiles
GULLS_PAUSE = (14.0, 40.0)  # seconds
GULLS_HIDE = 0.2  # they do not fly in a stronger storm than this


class Ambience:
    def __init__(self) -> None:
        self.next_gulls_in = 5.0

    def refresh(self, place: Vec3, storm: float) -> None:
        """place: what the camera looks at. storm: its strength from 0 to 1."""
        x, y = place.x, -place.z
        from_shore = max(min(x, GRID_WIDTH - x, y, GRID_HEIGHT - y), 0) / (min(GRID_WIDTH, GRID_HEIGHT) / 2)
        sounds.keep_playing("waves", INLAND_WAVES + (1 - INLAND_WAVES) * (1 - from_shore) ** 2)
        fire = to_3d(*FIRE_TILE)
        sounds.keep_playing("fire", max(1 - distance((place.x, place.z), (fire.x, fire.z)) / FIRE_HEARD, 0) ** 1.5)
        sounds.keep_playing("storm", storm)

        self.next_gulls_in -= time.dt
        if self.next_gulls_in <= 0:
            self.next_gulls_in = random.uniform(*GULLS_PAUSE)
            if storm < GULLS_HIDE:
                sounds.play("gulls", loudness=random.uniform(0.4, 1.0))

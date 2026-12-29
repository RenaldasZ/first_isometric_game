"""What the land of the forest is like at every place: how high, how grassy, how dark. Has no graphics."""
from math import hypot, sqrt

from client.world.terrain import distance_outside_map, smooth_noise
from shared.forest import BEACH_ENDS, CLEARING, CLEARING_SIZE, MEADOW, MEADOW_SIZE, SHORE, STREAM_HALF_WIDTH, distance_to_paths, distance_to_stream
from shared.world import WIDEST

STREAM_DEPTH = 0.80
BANK = 0.75  # tiles from where the ground begins to go down to where it is the deepest
PATH_WIDTH = 0.75  # tiles from its middle


def forest_height(x: float, z: float) -> float:
    """Flat where players walk. The beach slopes into the sea, the stream has a bed, and there are hills around."""
    y = -z
    to_sea = (SHORE - x - y) / sqrt(2)
    if to_sea > 0:
        coast = 0.75 + 0.6 * smooth_noise(x * 0.3, y * 0.3, seed=1)
        return max(-0.16 * to_sea * coast, -3.0)
    height = 0.0
    away = distance_outside_map(x, z, WIDEST) - 1
    if away > 0:
        height = 1.5 * smooth_noise(x * 0.16, y * 0.16, seed=4) * smooth_step(away / 6) * smooth_step(-to_sea / 5)
    depth = smooth_step((STREAM_HALF_WIDTH - 0.15 - distance_to_stream(x, y)) / BANK)
    return height - (height + STREAM_DEPTH) * depth


def forest_grass(x: float, z: float) -> float:
    """0 = bare ground, 1 = grass. The most of it grows in the clearing and in the meadow, where there is light."""
    y = -z
    inland = smooth_step((x + y - BEACH_ENDS + 2.5) / 4)
    if not inland:
        return 0.0
    patches = smooth_noise(x * 0.23, y * 0.23, 2) * 0.6 + smooth_noise(x * 0.6, y * 0.6, 3) * 0.4
    light = smooth_step((CLEARING_SIZE + 2 - hypot(x - CLEARING[0], y - CLEARING[1])) / 3)
    light = max(light, 1.6 * smooth_step((MEADOW_SIZE + 2 - hypot(x - MEADOW[0], y - MEADOW[1])) / 3))
    grass = min(max((patches - 0.24 + 0.20 * light) * 3.2, 0), 1)
    trodden = 1 - smooth_step((distance_to_paths(x, y) - PATH_WIDTH + 0.5 * (patches - 0.5)) / 0.7)
    wet = 1 - smooth_step((distance_to_stream(x, y) - STREAM_HALF_WIDTH + 0.45) / 0.4)
    return grass * inland * (1 - trodden) * (1 - wet)


def forest_earth(x: float, z: float) -> float:
    """0 = the sand of the beach, 1 = dark earth."""
    return smooth_step((x - z - BEACH_ENDS + 4.5) / 6)


def smooth_step(part: float) -> float:
    part = min(max(part, 0), 1)
    return part * part * (3 - 2 * part)

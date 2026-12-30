"""What the land is like at every place: how high and how grassy. Has no graphics."""
from math import floor, hypot, sin

from shared.world import GRID_HEIGHT, GRID_WIDTH

WATER_LEVEL = -0.35
BEACH = 12  # tiles of ground around the map; its outer part is under water

# People have trodden down the grass here: (x, y, how far from it), in tiles.
BARE_PLACES = (
    (26, 17, 2.7), (25.6, 19.6, 1.0), (24.6, 21.0, 0.6), (23.2, 22.4, 0.6), (22.2, 23.8, 0.6),  # house, path
    (21.5, 25.5, 1.5), (19.7, 23.6, 0.5),  # fire, Aithra
    (25.6, 23.5, 1.5), (27, 23.5, 1.5), (28.4, 23.5, 1.5),  # garden
)


def smooth_noise(x: float, y: float, seed: int = 0) -> float:
    """Random values from 0 to 1 that change gradually from place to place."""
    cx, cy = floor(x), floor(y)
    fx, fy = x - cx, y - cy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    # Looks random, but is always the same for the same corner.
    spot = cx * 127.1 + cy * 311.7 + seed * 74.7
    a, b = sin(spot) * 43758.5453 % 1, sin(spot + 127.1) * 43758.5453 % 1
    c, d = sin(spot + 311.7) * 43758.5453 % 1, sin(spot + 438.8) * 43758.5453 % 1
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def distance_outside_map(x: float, z: float, width: int = GRID_WIDTH) -> float:
    """0 on the map (of the island, if its width is not given), growing with the distance from its edge."""
    dx = max(-x, x - width, 0)
    dz = max(z, -GRID_HEIGHT - z, 0)
    return hypot(dx, dz)


def ground_height(x: float, z: float) -> float:
    """Flat on the map, then an uneven beach that slopes into the sea."""
    away = distance_outside_map(x, z) - 0.6
    if away <= 0:
        return 0.0
    coast = 0.45 + 1.1 * smooth_noise(x * 0.22, z * 0.22, seed=1)
    return max(-0.17 * away * coast, -3.0)


def grassiness(x: float, z: float) -> float:
    """0 = sand, 1 = grass. The coast is always sandy."""
    edge = min(x, GRID_WIDTH - x, -z, GRID_HEIGHT + z)
    inland = min(max((edge - 0.5) / 5, 0), 1)
    if not inland:
        return 0.0
    patches = smooth_noise(x * 0.14, z * 0.14, 2) * 0.65 + smooth_noise(x * 0.4, z * 0.4, 3) * 0.35
    return min(max((patches - 0.30) * 3.2, 0), 1) * inland * (1 - trodden(x, z))


def trodden(x: float, z: float) -> float:
    """1 = bare ground, 0 = nobody walks here."""
    away = min(hypot(x - bare_x, -z - bare_y) - radius for bare_x, bare_y, radius in BARE_PLACES)
    return min(max(1 - away / 0.9, 0), 1)

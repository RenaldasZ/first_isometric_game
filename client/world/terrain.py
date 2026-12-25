"""What the land is like at every place: how high and how grassy. Has no graphics."""
from math import floor, hypot, sin

from shared.world import GRID_HEIGHT, GRID_WIDTH

WATER_LEVEL = -0.35
BEACH = 12  # tiles of ground around the map; its outer part is under water


def smooth_noise(x: float, y: float, seed: int = 0) -> float:
    """Random values from 0 to 1 that change gradually from place to place."""
    def corner(cx: int, cy: int) -> float:
        value = sin(cx * 127.1 + cy * 311.7 + seed * 74.7) * 43758.5453
        return value - floor(value)

    cx, cy = floor(x), floor(y)
    fx, fy = x - cx, y - cy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = corner(cx, cy) * (1 - fx) + corner(cx + 1, cy) * fx
    bottom = corner(cx, cy + 1) * (1 - fx) + corner(cx + 1, cy + 1) * fx
    return top * (1 - fy) + bottom * fy


def distance_outside_map(x: float, z: float) -> float:
    """0 on the map, growing with the distance from its edge."""
    dx = max(-x, x - GRID_WIDTH, 0)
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
    patches = smooth_noise(x * 0.14, z * 0.14, 2) * 0.65 + smooth_noise(x * 0.4, z * 0.4, 3) * 0.35
    edge = min(x, GRID_WIDTH - x, -z, GRID_HEIGHT + z)
    inland = min(max((edge - 0.5) / 5, 0), 1)
    return min(max((patches - 0.30) * 3.2, 0), 1) * inland

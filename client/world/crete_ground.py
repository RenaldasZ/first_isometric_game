"""What the land of Crete is like at every place: how high, how grassy, how dark. Has no graphics."""
from client.world.terrain import distance_outside_map, smooth_noise
from shared.crete import DIVE_TILE, HILL_TOP, OLIVES, PALACE_FROM, PALACE_TO, ROAD_HALF_WIDTH, SHORE, distance_to_road, hill_height

DEEP_FROM, DEEP_HALF_WIDTH = 0.4, 5.5  # tiles from the shore and to both sides, where players dive
YARD_ENDS = HILL_TOP + 0.6  # y; the paved yard before the palace


def crete_height(x: float, z: float) -> float:
    """Players walk up the hill. Around the map there are more hills, and the beach slopes into the sea."""
    y = -z
    to_sea = y - SHORE
    if to_sea > 0:
        coast = 0.75 + 0.6 * smooth_noise(x * 0.3, y * 0.3, seed=1)
        deep = _smooth(1 - abs(x - DIVE_TILE[0] - 0.5) / DEEP_HALF_WIDTH) * max(to_sea - DEEP_FROM, 0)
        return max(-0.16 * to_sea * coast - 0.46 * deep, -3.0)
    height = hill_height(y)
    away = distance_outside_map(x, z) - 4
    if away > 0:
        height += 2.4 * smooth_noise(x * 0.14, y * 0.14, seed=6) * _smooth(away / 8) * _smooth(-to_sea / 9)
    return height


def crete_grass(x: float, z: float) -> float:
    """0 = bare ground, 1 = grass. It is a dry land, so the grass grows in patches; under the olives there is more of it."""
    y = -z
    inland = _smooth((SHORE - 2.5 - y) / 4)
    if not inland:
        return 0.0
    patches = smooth_noise(x * 0.2, y * 0.2, 2) * 0.6 + smooth_noise(x * 0.6, y * 0.6, 3) * 0.4
    shade = max(_smooth((2.6 - abs(x - tree_x - 0.5) - abs(y - tree_y - 0.5)) / 2.6) for tree_x, tree_y in OLIVES)
    grass = min(max((patches - 0.34 + 0.25 * shade) * 3.0, 0), 1)
    trodden = 1 - _smooth((distance_to_road(x, y) - ROAD_HALF_WIDTH - 0.5 * patches) / 0.8)
    if y < YARD_ENDS + 0.7 and PALACE_FROM - 1 < x < PALACE_TO + 1:
        return 0.0
    return grass * inland * (1 - trodden)


def crete_earth(x: float, z: float) -> float:
    """0 = the sand of the beach, 1 = dark earth. Here the earth is light and dry."""
    return 0.38 * _smooth((SHORE - 1 + z) / 6)


def _smooth(part: float) -> float:
    part = min(max(part, 0), 1)
    return part * part * (3 - 2 * part)

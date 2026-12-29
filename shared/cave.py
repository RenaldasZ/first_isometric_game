"""The map of the cave of Polyphemus. The rock leaves only a round hall in the middle of it."""
from math import atan2, cos, hypot, pi, sin

from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Area, Tile, tiles_of

CENTER = (20.5, 20.5)  # x and y on the map, of the hall
HALF_LENGTH, HALF_WIDTH = 10.0, 8.2  # tiles, along x and along y
OPENING_Y = 20.5  # the way out is in the wall at the smallest x
CAVE_SPAWN: Tile = (12, 20)  # right inside the opening
FROM_WALL = 0.75  # tiles from the wall to the middle of the nearest tile where somebody can stand
EMBERS: Area = (20, 19, 2, 2)  # the fire of a giant
PILLARS: tuple[Area, ...] = ((15, 15, 2, 2), (25, 15, 2, 2), (15, 24, 2, 2), (25, 23, 2, 2))
MILK_PAILS: tuple[Tile, ...] = ((20, 13), (21, 13), (22, 13), (21, 14))
CHEESE_RACK: Area = (17, 13, 2, 1)
ROCK_PILES: dict[Tile, tuple[float, float]] = {  # where he stands when he takes a rock to throw: the middle of the pile
    (23, 14): (23.6, 12.7), (29, 20): (31.1, 20.4), (20, 26): (20.4, 28.3),
}
CLUB_TILE: Tile = (16, 17)  # his club leans on the pillar behind it


def wall_distance(angle: float) -> float:
    """From the center to the wall, in this direction. 0 = along x, a quarter of the turn = along y."""
    oval = 1 / hypot(cos(angle) / HALF_LENGTH, sin(angle) / HALF_WIDTH)
    from_opening = abs(abs(angle) - pi)
    uneven = 0.055 * sin(3 * angle + 1.0) + 0.035 * sin(5 * angle + 2.0) + 0.02 * sin(9 * angle)
    return oval * (1 + uneven * min(from_opening / 0.5, 1))  # and even around the opening


def from_wall(x: float, y: float) -> float:
    """Tiles from here to the wall; negative inside the rock."""
    dx, dy = x - CENTER[0], y - CENTER[1]
    return wall_distance(atan2(dy, dx)) - hypot(dx, dy)


CAVE_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if from_wall(x + 0.5, y + 0.5) < FROM_WALL}
    | tiles_of(EMBERS) | tiles_of(CHEESE_RACK) | {tile for pillar in PILLARS for tile in tiles_of(pillar)} | {*MILK_PAILS, CLUB_TILE} | OUTSIDE
)

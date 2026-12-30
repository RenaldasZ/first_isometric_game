"""The map of the hall where Minos receives his guests. Its walls leave only a rectangle in the middle of the map."""
from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Area, Tile, tiles_of

HALL: Area = (12, 12, 17, 15)
HALL_DOOR: Tile = (20, 26)  # right inside the door
YARD_WAY: Tile = (28, 20)  # by the door that leads to the yard with the bulls
HALL_SPAWN: Tile = (18, 20)
MINOS_TILE: Tile = (20, 15)  # he stands in front of his throne
THRONE: Area = (20, 12, 1, 1)
BENCHES: tuple[Area, ...] = ((13, 12, 6, 1), (22, 12, 6, 1))  # of stone, along the wall at both sides of the throne
COLUMNS: tuple[Tile, ...] = ((16, 16), (16, 20), (16, 24), (24, 16), (24, 20), (24, 24))
BRAZIERS: tuple[Tile, ...] = ((18, 14), (22, 14))
BASIN: Area = (12, 20, 3, 4)  # steps go down into it, and nobody knows what for
VESSELS: tuple[Tile, ...] = ((27, 25), (26, 25), (27, 24))


def _is_in_hall(x: int, y: int) -> bool:
    left, far, width, depth = HALL
    return left <= x < left + width and far <= y < far + depth


HALL_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if not _is_in_hall(x, y)}
    | {MINOS_TILE, *COLUMNS, *BRAZIERS, *VESSELS} | tiles_of(THRONE) | tiles_of(BASIN)
    | {tile for bench in BENCHES for tile in tiles_of(bench)} | OUTSIDE
)

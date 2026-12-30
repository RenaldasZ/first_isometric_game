"""The map of the yard in the middle of the palace, where people leap over bulls. Its walls leave only a rectangle of the map."""
from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Area, Tile, tiles_of

YARD: Area = (9, 7, 22, 25)
YARD_DOOR: Tile = (9, 19)  # right inside the door that leads to the hall
YARD_SPAWN: Tile = (12, 21)
SAND: Area = (13, 12, 15, 17)  # around it are flat stones
STANDS: Area = (13, 7, 12, 2)  # steps of stone where people sit and watch
GATE: Area = (25, 7, 3, 1)  # of wood, in the far wall
LABYRINTH_DOOR: Area = (28, 7, 3, 1)  # the free tiles in front of its grate
LABYRINTH_WAY: Tile = (28, 7)  # the one from which players go in
DAEDALUS_TILE: Tile = (29, 6)  # behind the grate, where nobody else can go
ARIADNE_TILE: Tile = (18, 11)  # at the edge of the sand
PORCH_COLUMNS: tuple[Tile, ...] = ((9, 17), (9, 21))  # they carry a small roof over the door
FIRES: tuple[Tile, ...] = ((11, 9), (29, 30))
AXES: tuple[Tile, ...] = ((11, 13), (11, 25))  # double axes of bronze on stands of stone
HORNS: Area = (29, 18, 1, 3)  # a big pair, by the low wall
JARS: tuple[Tile, ...] = ((9, 30), (9, 31), (10, 31))


def _is_in_yard(x: int, y: int) -> bool:
    left, far, width, depth = YARD
    return left <= x < left + width and far <= y < far + depth


YARD_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if not _is_in_yard(x, y)}
    | {ARIADNE_TILE, *PORCH_COLUMNS, *FIRES, *AXES, *JARS} | tiles_of(STANDS) | tiles_of(GATE) | tiles_of(HORNS) | OUTSIDE
)

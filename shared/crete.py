"""The map of Crete, where the third chapter begins: a beach, a hill, and on it the palace of Minos.

The sea is at the bottom, toward bigger y. This is the only place that is not flat: players walk up the hill.
"""
from math import hypot

from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Area, Tile, tiles_of

SHORE = 32.0  # y of the line where the beach begins to slope into the sea; nobody walks beyond it
HILL_FOOT, HILL_TOP = 28.5, 16.0  # y where the hill begins, and where it is flat again
HILL = 2.8  # tiles; how high it is
CRETE_SPAWN: Tile = (17, 26)
CRETE_BOAT: Area = (22, 31, 3, 3)
DIVE_TILE: Tile = (28, 31)  # beside the boat the sea gets deep at once: here players go down to its bottom
CRETE_ICARUS_TILE: Tile = (21, 30)  # he goes no farther than this
# After the labyrinth: Theseus among the people before the palace, Ariadne away from them, and later by his ship.
THESEUS_CROWD_TILE: Tile = (20, 16)
ARIADNE_ASIDE_TILE: Tile = (29, 16)
THESEUS_SHIP_TILE: Tile = (14, 30)
CROWD: tuple[tuple[float, float], ...] = (  # the young people from Athens stand at both sides of him; x and y
    (23.5, 14.4), (24.4, 13.7), (18.1, 14.5), (17.2, 14.9), (23.4, 15.5), (24.5, 14.9), (17.9, 15.6), (17.0, 16.1),
    (25.3, 14.2), (25.2, 15.7), (18.2, 16.8), (17.4, 17.1), (24.1, 16.3), (18.6, 17.9),
)
CROWD_TILES = frozenset({(int(x), int(y)) for x, y in CROWD} | {THESEUS_CROWD_TILE})  # for those who see them
ROAD_X, ROAD_HALF_WIDTH = 20.5, 1.1  # paved with stones, from the door to the beach
ROAD_ENDS = 29.0  # y

PALACE_FRONT = 13  # y; everything behind it is the palace
PALACE_FROM, PALACE_TO = 8, 33  # x
PORCH: Area = (15, 11, 11, 2)  # its roof stands on columns
PALACE_DOOR: Tile = (20, 11)  # in front of it
COLUMNS: tuple[Tile, ...] = ((15, 12), (17, 12), (23, 12), (25, 12))
FIRES: tuple[Tile, ...] = ((13, 14), (27, 14))  # they burn in bronze bowls at both sides of the porch
HORNS: Area = (9, 16, 4, 1)  # the stone horns in the yard
JARS: tuple[Tile, ...] = ((29, 13), (30, 13), (31, 13), (30, 14))  # as tall as a man
OLIVES: tuple[Tile, ...] = (
    (5, 18), (11, 20), (4, 23), (14, 23), (8, 25), (26, 19), (31, 18), (36, 20), (28, 24), (34, 25), (37, 28), (2, 28),
)
CYPRESSES: tuple[Tile, ...] = ((3, 14), (6, 14), (34, 14), (37, 15), (16, 18), (24, 18))
ROCKS: tuple[Tile, ...] = ((12, 28), (13, 28), (30, 29), (7, 30), (35, 30), (17, 25))


def hill_height(y: float) -> float:
    """How high the ground is here, without the slope into the sea."""
    part = min(max((HILL_FOOT - y) / (HILL_FOOT - HILL_TOP), 0), 1)
    return HILL * part * part * (3 - 2 * part)


def distance_to_road(x: float, y: float) -> float:
    return hypot(x - ROAD_X, max(y - ROAD_ENDS, PALACE_FRONT - y, 0))


CRETE_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for x in range(GRID_WIDTH) for y in range(PALACE_FRONT) if (x, y) not in tiles_of(PORCH)}
    | {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if y >= SHORE}
    | {CRETE_ICARUS_TILE, *COLUMNS, *FIRES, *JARS, *OLIVES, *CYPRESSES, *ROCKS} | tiles_of(CRETE_BOAT) | tiles_of(HORNS) | OUTSIDE
)

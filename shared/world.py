"""World rules used by both the client and the server, so they can never disagree."""
from typing import Literal, get_args

Tile = tuple[int, int]
PlaceName = Literal["island", "forest", "cave", "crete", "throne", "yard", "labyrinth", "seabed"]  # see places.py; this file is about the island and what is common to all
Direction = Literal[
    "up", "down", "left", "right",
    "up_left", "up_right", "down_left", "down_right",
]

GRID_WIDTH = 40
GRID_HEIGHT = 40
WIDEST = 56  # tiles: the forest is wider than the other places, see places.py
SPAWN_TILE: Tile = (5, 5)
TREE_TILE: Tile = (GRID_WIDTH // 2, GRID_HEIGHT // 2)
AITHRA_TILE: Tile = (19, 22)  # she stands by the tree

# The village around the tree. Areas are (x, y, width, height).
Area = tuple[int, int, int, int]
HOUSE: Area = (24, 15, 4, 4)
PITCHFORK_TILE: Tile = (24, 18)  # the first pitchfork leans on the house, left of the door
GARDEN_BEDS: tuple[Area, ...] = ((25, 22, 4, 1), (25, 24, 4, 1))  # with a path between them
GARDEN_JAR: Tile = (25, 23)  # closes the end of that path, where the fence is
BASKET_TILE: Tile = (29, 24)  # for the vegetables, beside the beds
VegetableKind = Literal["cabbage", "onion", "turnip"]
VEGETABLES: tuple[tuple[Tile, VegetableKind], ...] = (  # the ripe ones, which Aithra asks to pick
    ((26, 22), "turnip"), ((28, 22), "turnip"),
    ((25, 24), "cabbage"), ((26, 24), "cabbage"), ((27, 24), "onion"), ((28, 24), "onion"),
)
FIRE_TILE: Tile = (21, 25)
LOGS: tuple[tuple[Tile, bool], ...] = (((19, 25), False), ((21, 27), True))  # two tiles; along x or not
BOAT: Area = (9, 0, 2, 3)
SHELL_TILE: Tile = (18, 1)  # a big seashell lies on a stone here; whoever blows into it calls a cyclops
STONE: Area = (8, 22, 3, 2)  # the heavy one that Theseus once lifted, in the west of the island
HEAVE_TILE: Tile = (9, 24)  # where to stand to lift it: in front of its middle
HAY_TILES: tuple[Tile, ...] = ((22, 29), (25, 28), (24, 31), (28, 29), (27, 32))  # the meadow


def tiles_of(area: Area) -> set[Tile]:
    x, y, width, height = area
    return {(x + i, y + j) for i in range(width) for j in range(height)}


OUTSIDE = frozenset((x, y) for x in range(GRID_WIDTH, WIDEST) for y in range(GRID_HEIGHT))  # of the narrower places
BLOCKED_TILES = frozenset(  # nobody can walk here
    {TREE_TILE, AITHRA_TILE, FIRE_TILE, GARDEN_JAR, BASKET_TILE, SHELL_TILE, *HAY_TILES}
    | tiles_of(HOUSE) | tiles_of(BOAT) | tiles_of(STONE)
    | {tile for bed in GARDEN_BEDS for tile in tiles_of(bed)}
    | {tile for (x, y), is_along_x in LOGS
       for tile in tiles_of((x, y, 2, 1) if is_along_x else (x, y, 1, 2))}
    | OUTSIDE
)
FREE_TILES = tuple(
    (x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if (x, y) not in BLOCKED_TILES
)

DIRECTIONS: tuple[Direction, ...] = get_args(Direction)
DIRECTION_VECTORS: dict[Direction, Tile] = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
    "up_left": (-1, -1),
    "up_right": (1, -1),
    "down_left": (-1, 1),
    "down_right": (1, 1),
}


def in_bounds(tile: Tile) -> bool:
    """On the map of the widest place. In the others, the rest of it is blocked."""
    return 0 <= tile[0] < WIDEST and 0 <= tile[1] < GRID_HEIGHT


def neighbor(tile: Tile, direction: Direction, blocked: frozenset[Tile] = BLOCKED_TILES) -> Tile | None:
    """Return the tile one step away, or None if that step leaves the map or is blocked.

    blocked: the tiles where nobody can walk; if nothing is said, those of the island.
    """
    dx, dy = DIRECTION_VECTORS[direction]
    target = (tile[0] + dx, tile[1] + dy)
    return target if in_bounds(target) and target not in blocked else None

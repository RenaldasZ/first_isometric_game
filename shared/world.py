"""World rules used by both the client and the server, so they can never disagree."""
from typing import Literal, get_args

Tile = tuple[int, int]
Direction = Literal[
    "up", "down", "left", "right",
    "up_left", "up_right", "down_left", "down_right",
]

GRID_WIDTH = 40
GRID_HEIGHT = 40
SPAWN_TILE: Tile = (5, 5)
TREE_TILE: Tile = (GRID_WIDTH // 2, GRID_HEIGHT // 2)

BLOCKED_TILES = frozenset({TREE_TILE})  # nobody can walk here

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
    return 0 <= tile[0] < GRID_WIDTH and 0 <= tile[1] < GRID_HEIGHT


def neighbor(tile: Tile, direction: Direction) -> Tile | None:
    """Return the tile one step away, or None if that step leaves the map or is blocked."""
    dx, dy = DIRECTION_VECTORS[direction]
    target = (tile[0] + dx, tile[1] + dy)
    return target if in_bounds(target) and target not in BLOCKED_TILES else None

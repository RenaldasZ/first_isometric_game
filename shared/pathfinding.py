from heapq import heappop, heappush
from math import inf, sqrt

from shared.world import (
    BLOCKED_TILES, DIRECTION_VECTORS, GRID_HEIGHT, GRID_WIDTH, Direction, Tile, neighbor,
)

DIAGONAL_COST = sqrt(2)


def _distance(a: Tile, b: Tile) -> float:
    """Shortest 8-way walking distance on an empty grid."""
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (DIAGONAL_COST - 1) * min(dx, dy)


def find_path(start: Tile, goal: Tile, blocked: frozenset[Tile] = BLOCKED_TILES) -> list[Direction]:
    """A* search. Returns the steps from start to goal, or as close to it as possible.

    blocked: the tiles where nobody can walk; if nothing is said, those of the island.
    """
    # Nobody can stand on a blocked tile, so come as near as the nearest free ones are.
    near_enough = min(_distance(tile, goal) for tile in _free_tiles(blocked)) if goal in blocked else 0
    open_set: list[tuple[float, Tile]] = [(0, start)]
    came_from: dict[Tile, tuple[Tile, Direction]] = {}
    cost_so_far: dict[Tile, float] = {start: 0}
    visited: set[Tile] = set()

    while open_set:
        _, current = heappop(open_set)
        if _distance(current, goal) <= near_enough:
            return _steps_to(current, came_from)
        if current in visited:
            continue
        visited.add(current)

        for direction, (dx, dy) in DIRECTION_VECTORS.items():
            next_tile = neighbor(current, direction, blocked)
            if next_tile is None:
                continue
            cost = cost_so_far[current] + (DIAGONAL_COST if dx and dy else 1)
            if cost < cost_so_far.get(next_tile, inf):
                cost_so_far[next_tile] = cost
                came_from[next_tile] = (current, direction)
                heappush(open_set, (cost + _distance(next_tile, goal), next_tile))

    return []  # there is no way


def _free_tiles(blocked: frozenset[Tile]) -> list[Tile]:
    tiles = ((x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT))
    return [tile for tile in tiles if tile not in blocked]


def _steps_to(tile: Tile, came_from: dict[Tile, tuple[Tile, Direction]]) -> list[Direction]:
    path: list[Direction] = []
    while tile in came_from:
        tile, direction = came_from[tile]
        path.append(direction)
    path.reverse()
    return path

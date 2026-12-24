from heapq import heappop, heappush
from math import inf, sqrt

from shared.world import DIRECTION_VECTORS, Direction, Tile, neighbor

DIAGONAL_COST = sqrt(2)


def _distance(a: Tile, b: Tile) -> float:
    """Shortest 8-way walking distance on an empty grid."""
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return max(dx, dy) + (DIAGONAL_COST - 1) * min(dx, dy)


def find_path(start: Tile, goal: Tile) -> list[Direction]:
    """A* search. Returns the steps from start to goal, or as close to it as possible."""
    open_set: list[tuple[float, Tile]] = [(0, start)]
    came_from: dict[Tile, tuple[Tile, Direction]] = {}
    cost_so_far: dict[Tile, float] = {start: 0}
    visited: set[Tile] = set()

    while open_set:
        _, current = heappop(open_set)
        if current == goal:
            break
        if current in visited:
            continue
        visited.add(current)

        for direction, (dx, dy) in DIRECTION_VECTORS.items():
            next_tile = neighbor(current, direction)
            if next_tile is None:
                continue
            cost = cost_so_far[current] + (DIAGONAL_COST if dx and dy else 1)
            if cost < cost_so_far.get(next_tile, inf):
                cost_so_far[next_tile] = cost
                came_from[next_tile] = (current, direction)
                heappush(open_set, (cost + _distance(next_tile, goal), next_tile))

    path: list[Direction] = []
    tile = goal if goal in cost_so_far else min(
        cost_so_far, key=lambda t: (_distance(t, goal), cost_so_far[t])
    )
    while tile in came_from:
        tile, direction = came_from[tile]
        path.append(direction)
    path.reverse()
    return path

"""The map of the forest, where the second chapter begins. It is as big as the island.

The sea is in the far corner, (0, 0). From the beach a path goes over the bridge to the clearing,
and from there two more paths lead to the edges of the map.
"""
import random
from math import hypot, inf, sqrt

from shared.world import GRID_HEIGHT, GRID_WIDTH, Area, Tile, tiles_of

Point = tuple[float, float]  # x and y on the map; (5, 5) is the corner of a tile, (5.5, 5.5) its middle

SHORE = 9.0  # x + y of the line where the beach begins to slope into the sea; nobody walks beyond it
BEACH_ENDS = 15.0  # x + y; no trees grow nearer to the sea
FOREST_SPAWN: Tile = (5, 5)
FOREST_BOAT: Area = (6, 0, 3, 3)
CLEARING: Point = (26.0, 25.0)
CLEARING_SIZE = 6.0  # tiles from its middle to the first trees
PATHS: tuple[tuple[Point, ...], ...] = (
    ((5.5, 5.5), (9.5, 8.5), (12.5, 12.5), (15.5, 14.8), (21.0, 15.2), (23.5, 19.0), CLEARING),
    (CLEARING, (29.0, 29.5), (33.0, 31.5), (35.5, 36.0), (38.0, 45.0)),
    (CLEARING, (30.5, 21.5), (34.0, 17.0), (46.0, 13.0)),
)
STREAM: tuple[Point, ...] = (
    (56.0, -9.0), (38.0, 1.5), (32.0, 5.0), (26.0, 6.5), (21.5, 9.5), (19.0, 12.5), (18.6, 15.0),
    (18.4, 17.5), (15.5, 21.5), (11.0, 24.5), (6.5, 30.0), (-2.0, 33.0), (-10.0, 31.0), (-26.0, 28.0),
)
STREAM_HALF_WIDTH = 1.3  # tiles that nobody can walk through, from its middle
BRIDGE: Area = (16, 14, 5, 2)  # along x
FALLEN_TREE: Area = (28, 20, 1, 4)  # lies at the edge of the clearing
HERACLES_TILE: Tile = (26, 22)  # he stands where he can see the whole clearing
POST_TILE: Tile = (23, 25)  # a wooden post wrapped in straw, for learning to fight
ICARUS_TILE: Tile = (39, 14)  # he sits under a tree by the third path
BUSH_TILE: Tile = (37, 18)  # the bush into which he falls
# Feathers of cranes by the stream. The player stands on this tile, and the feather is at its right edge.
FEATHERS: tuple[Tile, ...] = ((33, 6), (25, 8), (22, 10), (21, 12), (18, 20))
BEE_TREE: Tile = (33, 27)  # an old hollow tree by the path to the wolves; bees live in it
WAX_TILE: Tile = (34, 27)  # where the player stands to reach into the hollow, on its right side
WOLF_DEN: Tile = (34, 34)  # by the path, deep in the forest; the wolves live around it
BOULDERS: tuple[Tile, ...] = ((11, 10), (14, 17), (22, 29), (33, 24), (23, 13), (10, 28), (36, 28))

TREES = 105  # at most
TREES_APART = 2.5  # tiles
FROM_PATH, FROM_STREAM = 1.7, 2.2  # tiles


def distance_to_line(line: tuple[Point, ...], x: float, y: float) -> float:
    """How far the nearest place on this bent line is."""
    nearest = inf
    for (start_x, start_y), (end_x, end_y) in zip(line, line[1:]):
        way_x, way_y, from_x, from_y = end_x - start_x, end_y - start_y, x - start_x, y - start_y
        part = min(max((from_x * way_x + from_y * way_y) / (way_x * way_x + way_y * way_y), 0), 1)
        away_x, away_y = from_x - part * way_x, from_y - part * way_y
        nearest = min(nearest, away_x * away_x + away_y * away_y)
    return sqrt(nearest)


def distance_to_paths(x: float, y: float) -> float:
    return min(distance_to_line(path, x, y) for path in PATHS)


def distance_to_stream(x: float, y: float) -> float:
    """From its middle."""
    return distance_to_line(STREAM, x, y)


def is_for_trees(x: float, y: float) -> bool:
    """Not on the beach, the paths, the clearing or in the water, and not where they would hide the boat."""
    return (
        x + y > BEACH_ENDS
        and distance_to_paths(x, y) > FROM_PATH
        and distance_to_stream(x, y) > FROM_STREAM
        and hypot(x - CLEARING[0], y - CLEARING[1]) > CLEARING_SIZE
        and not (abs(x - y - FOREST_BOAT[0]) < 4 and x + y < BEACH_ENDS + 9)
    )


def _plant_trees() -> tuple[Tile, ...]:
    rng = random.Random(4)  # the same forest for the server and for every player
    others = BOULDERS + tuple(tiles_of(FALLEN_TREE))
    trees: list[Tile] = []
    for _ in range(4000):
        tile = (int(rng.random() * GRID_WIDTH), int(rng.random() * GRID_HEIGHT))
        near = min((hypot(tile[0] - x, tile[1] - y) for x, y in (*trees, *others)), default=TREES_APART)
        if near >= TREES_APART and is_for_trees(tile[0] + 0.5, tile[1] + 0.5):
            trees.append(tile)
        if len(trees) == TREES:
            break
    return tuple(trees)


FOREST_TREES = _plant_trees()


def _is_in_water(x: int, y: int) -> bool:
    if (x, y) in tiles_of(BRIDGE):
        return False
    return x + y + 1 < SHORE or distance_to_stream(x + 0.5, y + 0.5) < STREAM_HALF_WIDTH


FOREST_BLOCKED = frozenset(  # nobody can walk here
    {*FOREST_TREES, *BOULDERS, HERACLES_TILE, POST_TILE, ICARUS_TILE, BUSH_TILE, BEE_TREE} | tiles_of(FALLEN_TREE) | tiles_of(FOREST_BOAT)
    | {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if _is_in_water(x, y)}
)

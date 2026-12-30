"""The map of the forest, where the second chapter begins. It is as high as the island, but wider.

The sea is in the far corner, (0, 0). From the beach a path goes over the bridge to the clearing,
and from there two more paths lead away: one to the wolves, and one to the east, to a meadow under a big rock with a cave.
"""
import random
from functools import cache
from math import hypot, inf, sqrt

from shared.world import GRID_HEIGHT, GRID_WIDTH, WIDEST, Area, Tile, tiles_of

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
    (CLEARING, (30.5, 21.5), (34.0, 17.0), (46.0, 13.0), (48.5, 9.0)),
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
SHORE_TILE: Tile = (10, 1)  # by the boat; there he waits when the story of the cave is over
# Feathers of cranes by the stream. The player stands on this tile, and the feather is at its right edge.
FEATHERS: tuple[Tile, ...] = ((33, 6), (25, 8), (22, 10), (21, 12), (18, 20))
BEE_TREE: Tile = (33, 27)  # an old hollow tree by the path to the wolves; bees live in it
WAX_TILE: Tile = (34, 27)  # where the player stands to reach into the hollow, on its right side
WOLF_DEN: Tile = (34, 34)  # by the path, deep in the forest; the wolves live around it
MEADOW: Point = (48.5, 13.8)  # at the end of the third path
MEADOW_SIZE = 6.2  # tiles from its middle to the first trees
MEADOW_VIEW = 16.0  # how far to both sides, as the camera sees it, no trees may hide the meadow
# The foot of the rock, seen from the meadow. Everything behind this line, toward smaller y, is stone.
ROCK_LINE: tuple[Point, ...] = ((42.6, 1.6), (43.6, 4.6), (45.6, 6.8), (48.5, 7.7), (52.0, 7.2), (55.0, 5.4), (60.0, 3.5))
CAVE_X = 48.5  # the middle of the opening of the cave
CAVE_DOOR: Tile = (48, 8)  # in front of it
DOOR_STONE: Area = (51, 8, 3, 1)  # the stone that can close the cave leans on the rock here
BOULDERS: tuple[Tile, ...] = ((11, 10), (14, 17), (22, 29), (33, 24), (23, 13), (10, 28), (36, 28))

TREES, EASTERN_TREES = 105, 46  # at most; the eastern ones grow around the meadow
TREES_APART = 2.5  # tiles
FROM_PATH, FROM_STREAM = 1.7, 2.2  # tiles


@cache
def _pieces_of(line: tuple[Point, ...]) -> list[tuple[float, float, float, float, float]]:
    """Every straight piece of a bent line: where it starts, how far it goes, and the square of its length."""
    pieces = []
    for (start_x, start_y), (end_x, end_y) in zip(line, line[1:]):
        way_x, way_y = end_x - start_x, end_y - start_y
        pieces.append((start_x, start_y, way_x, way_y, way_x * way_x + way_y * way_y))
    return pieces


def distance_to_line(line: tuple[Point, ...], x: float, y: float) -> float:
    """How far the nearest place on this bent line is. A forest needs it 200 000 times, so it has to be quick."""
    nearest = inf
    for start_x, start_y, way_x, way_y, square in _pieces_of(line):
        from_x, from_y = x - start_x, y - start_y
        part = (from_x * way_x + from_y * way_y) / square
        if part > 0:
            if part > 1:
                part = 1
            from_x -= part * way_x
            from_y -= part * way_y
        away = from_x * from_x + from_y * from_y
        if away < nearest:
            nearest = away
    return sqrt(nearest)


def distance_to_paths(x: float, y: float) -> float:
    return min(distance_to_line(path, x, y) for path in PATHS)


def distance_to_stream(x: float, y: float) -> float:
    """From its middle."""
    return distance_to_line(STREAM, x, y)


def rock_foot(x: float) -> float:
    """The y where the rock begins, or a very small one where there is no rock."""
    for (start_x, start_y), (end_x, end_y) in zip(ROCK_LINE, ROCK_LINE[1:]):
        if start_x <= x <= end_x:
            return start_y + (end_y - start_y) * (x - start_x) / (end_x - start_x)
    return -inf


def _is_before_meadow(x: float, y: float) -> bool:
    """Between the meadow and the camera. Only in the eastern part, so the older forest stays as it was."""
    dx, dy = x - MEADOW[0], y - MEADOW[1]
    return x >= GRID_WIDTH and abs(dx - dy) < MEADOW_VIEW and -5 < dx + dy < 1.4 * MEADOW_VIEW


def is_for_trees(x: float, y: float) -> bool:
    """Not on the beach, the paths, the clearing, the meadow, the rock or in the water, and not where they would hide the boat."""
    return (
        x + y > BEACH_ENDS
        and distance_to_paths(x, y) > FROM_PATH
        and distance_to_stream(x, y) > FROM_STREAM
        and hypot(x - CLEARING[0], y - CLEARING[1]) > CLEARING_SIZE
        and hypot(x - MEADOW[0], y - MEADOW[1]) > MEADOW_SIZE
        and y > rock_foot(x) + 1
        and not _is_before_meadow(x, y)
        and not (abs(x - y - FOREST_BOAT[0]) < 4 and x + y < BEACH_ENDS + 9)
    )


def _plant_trees() -> tuple[Tile, ...]:
    others = BOULDERS + tuple(tiles_of(FALLEN_TREE))
    trees: list[Tile] = []
    # The seeds make the same forest for the server and for every player.
    for seed, first_x, width, most in ((4, 0, GRID_WIDTH, TREES), (5, GRID_WIDTH, WIDEST - GRID_WIDTH, TREES + EASTERN_TREES)):
        rng = random.Random(seed)
        for _ in range(4000):
            tile = (first_x + int(rng.random() * width), int(rng.random() * GRID_HEIGHT))
            near = min((hypot(tile[0] - x, tile[1] - y) for x, y in (*trees, *others)), default=TREES_APART)
            if near >= TREES_APART and is_for_trees(tile[0] + 0.5, tile[1] + 0.5):
                trees.append(tile)
            if len(trees) == most:
                break
    return tuple(trees)


FOREST_TREES = _plant_trees()


def _is_in_rock(x: int, y: int) -> bool:
    return y < rock_foot(x + 0.5)


def _is_in_water(x: int, y: int) -> bool:
    if (x, y) in tiles_of(BRIDGE):
        return False
    return x + y + 1 < SHORE or distance_to_stream(x + 0.5, y + 0.5) < STREAM_HALF_WIDTH


FOREST_BLOCKED = frozenset(  # nobody can walk here
    {*FOREST_TREES, *BOULDERS, HERACLES_TILE, POST_TILE, ICARUS_TILE, BUSH_TILE, BEE_TREE} | tiles_of(FALLEN_TREE) | tiles_of(FOREST_BOAT) | tiles_of(DOOR_STONE)
    | {(x, y) for x in range(WIDEST) for y in range(GRID_HEIGHT) if _is_in_water(x, y) or _is_in_rock(x, y)}
)

"""The fight in the dark hall of the labyrinth. Everybody there sees the same.

No weapon helps against the Minotaur. He runs in a straight line and does not turn aside: whoever leaps over him lets him
hit the wall. The server goes from one stage to the next, see server/minotaur.py.
"""
from typing import Literal

from shared.labyrinth import DARK_HALL, LABYRINTH_BLOCKED, PILLARS
from shared.pathfinding import find_path
from shared.world import Tile, tiles_of

Stage = Literal["away", "comes", "horns", "dark", "rage", "falls", "lies", "sky", "still"]
STAGES: tuple[Stage, ...] = (
    "away",  # only his steps are heard behind the walls
    "comes",  # he walks into the hall and bellows
    "horns",  # he runs at the players and hits the walls
    "dark",  # the same, but he has put out the torches
    "rage",  # only his name stops him; then he breaks a pillar
    "falls",  # without pillars the roof has fallen, and he is on his knees
    "lies",  # he waits, and does not know for what
    "sky",  # somebody has called him by his name; he looks at the stars and lies down
    "still",
)
COMES_FROM: Tile = (32, 8)
STOPS_AT: Tile = (32, 14)
CRASHES = 3  # into the walls, in each of the first two parts
HP_FOR_CRASH, HP_FOR_PILLAR = 100, 75
BELLOWS_FOR = 2.3  # seconds
TORCHES_OUT_AT = 0.9  # seconds from the beginning of "dark"
HEARS_FOR = 3.25  # seconds that he stands when he hears his name; see HEAR_KEYS in tools/minotaur_moves.py
NAME_PAUSE = 7.0  # seconds before it stops him again
BREAKS_AT = 18 / 24  # seconds from the beginning of the blow; see BREAK_KEYS there
BREAKS_FOR = 1.75
STONES_FALL_IN = 1.4  # seconds after a pillar has broken
STONE_HURTS = 1.1  # tiles around the place where one falls
FALLS_FOR = 3.2  # seconds until somebody can come to him
NAME_DISTANCE = 3.2  # tiles, when he is on his knees
LOOKS_UP, SEES_FOR, LIES_DOWN = 4.0, 7.0, 4.0  # seconds: see the client
SKY_LASTS = LOOKS_UP + SEES_FOR + LIES_DOWN

HALL = frozenset(tiles_of(DARK_HALL))
HALL_GROUND = HALL - LABYRINTH_BLOCKED  # where he walks and runs


def has_come(stage: Stage, first: Stage) -> bool:
    """Is it this stage already, or a later one?"""
    return STAGES.index(stage) >= STAGES.index(first)


def is_fighting(stage: Stage) -> bool:
    return stage in ("horns", "dark", "rage")


def opens_toward(tile: Tile) -> tuple[float, float]:
    """Where he looks when he falls on his knees beside a broken pillar: there is enough room to lie down, and his face is seen."""
    ways = [(0.8, 0.6), (0.6, 0.8), (1.0, 0.0), (0.0, 1.0), (0.8, -0.6), (-0.6, 0.8), (-1.0, 0.0), (0.0, -1.0)]

    def is_free(way: tuple[float, float]) -> bool:
        return all((round(tile[0] + way[0] * step), round(tile[1] + way[1] * step)) in HALL_GROUND for step in (1, 2, 2.8))

    return next((way for way in ways if is_free(way)), ways[0])


def way_to_pillar(start: Tile, pillar: int, blocked: frozenset[Tile]) -> tuple[Tile, list] | None:
    """The nearest place beside it, and the way there."""
    x, y = PILLARS[pillar]
    ways = []
    for place in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        if place == start:
            return place, []
        path = find_path(start, place, blocked)
        if path:
            ways.append((place, path))
    return min(ways, key=lambda way: len(way[1]), default=None)

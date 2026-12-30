"""The map of the sea bottom, where the ring of Minos fell: sand, reefs, sea grass and the palace of Poseidon.

The palace is at the top, toward smaller y. A few wide steps lead up to it.
"""
from math import hypot

from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Tile

MIDDLE = 20.5  # x; both halves of the palace are the same
RISE_TILE: Tile = (20, 34)  # here players come down from the shore, and here they go up again
SEABED_SPAWN: Tile = (19, 31)

STEPS_FROM, STEPS_TO = 17.5, 15.5  # y where the steps begin, and where they end
PLATFORM = 0.72  # tiles; how high they lead
PLATFORM_HALF_WIDTH = 11.5  # the steps are as wide
PALACE_FRONT = 11  # y; everything behind it is the palace
POSEIDON_TILE: Tile = (20, 12)  # before the dark gate
AMPHITRITE_TILE: Tile = (18, 14)  # above the steps
PORCH_COLUMNS: tuple[Tile, ...] = tuple((x, 14) for x in (11, 14, 26, 29))
ROAD_COLUMNS: tuple[Tile, ...] = tuple((x, y) for y in (20, 24, 28) for x in (16, 24))
PEARLS: tuple[Tile, ...] = ((17, 18), (23, 18))  # they shine in open shells at both sides of the steps
AMPHORAE: tuple[Tile, ...] = ((12, 31), (13, 32), (27, 32))  # from a ship that never came home

Reef = tuple[float, float, float]  # x and y of its middle, and how wide it is from there
REEFS: tuple[Reef, ...] = (
    (4.0, 19.5, 1.9), (9.5, 26.0, 1.5), (3.0, 29.0, 1.7), (7.5, 35.5, 1.9), (14.0, 37.5, 1.1), (12.0, 21.0, 0.9),
    (35.0, 21.0, 2.0), (31.0, 26.5, 1.4), (37.5, 29.5, 1.8), (32.5, 34.5, 1.8), (26.0, 37.5, 1.2), (29.5, 20.5, 0.9),
)
MEADOWS: tuple[Reef, ...] = (  # of sea grass; players walk through it
    (7.0, 22.5, 2.6), (5.5, 32.0, 2.4), (12.5, 27.5, 2.0), (11.5, 34.0, 2.2), (34.0, 24.5, 2.6), (28.5, 30.0, 2.3), (35.5, 33.0, 2.2),
    (29.0, 35.0, 1.8), (27.8, 23.5, 1.6), (17.5, 36.8, 1.7), (2.0, 24.0, 2.0), (38.0, 25.5, 2.0),
)


def seabed_height(x: float, y: float) -> float:
    """The bottom is flat, and only the steps go up."""
    part = min(max((STEPS_FROM - y) / (STEPS_FROM - STEPS_TO), 0), 1)
    aside = min(max((PLATFORM_HALF_WIDTH - abs(x - MIDDLE)) / 0.02, 0), 1)
    return PLATFORM * part * aside


def is_on_reef(x: float, y: float) -> bool:
    return any(hypot(x - reef_x, y - reef_y) < size + 0.25 for reef_x, reef_y, size in REEFS)


def _is_palace(x: int, y: int) -> bool:
    """Nobody climbs the platform from its sides: low walls stand there."""
    is_beside = PLATFORM_HALF_WIDTH - 1 < abs(x + 0.5 - MIDDLE) < PLATFORM_HALF_WIDTH + 1
    return y < PALACE_FRONT or y < STEPS_FROM and is_beside


SEABED_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if _is_palace(x, y) or is_on_reef(x + 0.5, y + 0.5)}
    | {*PORCH_COLUMNS, *ROAD_COLUMNS, *PEARLS, *AMPHORAE, POSEIDON_TILE, AMPHITRITE_TILE} | OUTSIDE
)

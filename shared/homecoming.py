"""The evening in the cave: Polyphemus comes home with his sheep and closes the opening. Everybody there sees the same.

The server goes from one stage to the next, see server/homecoming.py. Clients only hear when each of them begins.
"""
from typing import Literal

from shared.cave import OPENING_Y
from shared.world import Area, Tile, tiles_of

Stage = Literal["day", "dusk", "wood", "flock", "shut", "home", "dawn", "open"]
STAGES: tuple[Stage, ...] = (
    "day",  # nobody is there but the players
    "dusk",  # it slowly gets dark
    "wood",  # firewood flies in through the opening
    "flock",  # the sheep come in, and he comes after them
    "shut",  # he rolls the stone over the opening
    "home",  # he stands by the fire
    "dawn",  # he rolls the stone away
    "open",  # the way out is free again
)
FALLS_IN = 0.75  # seconds in which the firewood flies
SETS_OFF = 3.4  # seconds from the beginning of the dawn until he stands by the stone
ROLL_TIME = 5.85  # seconds until the stone is in its place: three pushes, see PUSH in client/scenes/homecoming.py
FIREWOOD: Area = (12, 17, 2, 2)  # where it lies
MIDDLE = int(OPENING_Y)
LANE = frozenset(tiles_of((11, MIDDLE - 2, 7, 4)))  # the way from the opening to the fire
STONE_TILE: Tile = (11, MIDDLE + 1)  # where he stands when he rolls the stone; it comes from this side
HIS_TILE: Tile = (15, MIDDLE - 1)  # and later: on the far side of the way, so that his face is seen


def has_come(stage: Stage, first: Stage) -> bool:
    """Is it this stage already, or a later one?"""
    return STAGES.index(stage) >= STAGES.index(first)


def is_lane_busy(stage: Stage) -> bool:
    """Then the sheep or the giant walk there, and no player can."""
    return stage in ("wood", "flock", "shut", "dawn")


def is_way_out_free(stage: Stage) -> bool:
    return stage in ("day", "dusk", "open")


def closed_tiles(stage: Stage) -> frozenset[Tile]:
    """Where players cannot walk, besides the walls of the cave."""
    wood = tiles_of(FIREWOOD) if has_come(stage, "wood") else frozenset()
    return frozenset(wood) | (LANE if is_lane_busy(stage) else frozenset())


def room_of_giant(tile: Tile) -> frozenset[Tile]:
    """The tiles that Polyphemus takes: he is more than twice as big as a man."""
    x, y = tile
    return frozenset({tile, (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)})

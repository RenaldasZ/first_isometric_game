"""The evening in the cave: Polyphemus comes home with his sheep, closes the opening and fights. Everybody there sees the same.

The server goes from one stage to the next, see server/homecoming.py. Clients only hear when each of them begins.
"""
from typing import Literal

from shared.cave import OPENING_Y
from shared.world import Area, Tile, tiles_of

Stage = Literal["day", "dusk", "wood", "flock", "shut", "home", "club", "fight", "beaten", "peace", "rises", "dawn", "open"]
STAGES: tuple[Stage, ...] = (
    "day",  # nobody is there but the players
    "dusk",  # it slowly gets dark
    "wood",  # firewood flies in through the opening
    "flock",  # the sheep come in, and he comes after them
    "shut",  # he rolls the stone over the opening
    "home",  # he stands by the fire and talks
    "club",  # he takes his club from the pillar and comes back
    "fight",
    "beaten",  # he lets the club go and sits down
    "peace",  # he sits and talks
    "rises",  # he gets up and goes to the fire
    "dawn",  # he rolls the stone away
    "open",  # the way out is free again
)
FALLS_IN = 0.75  # seconds in which the firewood flies
SETS_OFF = 3.4  # seconds from the beginning of the dawn until he stands by the stone
ROLL_TIME = 5.85  # seconds until the stone is in its place: three pushes, see PUSH in client/scenes/homecoming.py
TAKES_CLUB = 1.6  # seconds from the beginning of "club" until he reaches for it
CLUB_TAKEN = TAKES_CLUB + 16 / 24  # it is in his hand; see TAKE_KEYS in tools/polyphemus_moves.py
COMES_BACK = 3.9  # with the club, to the place where he talked: beside the pillar there is no room for a fight
CLUB_LASTS = 5.3
SITS_DOWN_IN = 4.0  # seconds from the beginning of "beaten" until he talks
RISES_IN = 3.0  # seconds from the beginning of "rises" until he walks
FIREWOOD: Area = (12, 17, 2, 2)  # where it lies
MIDDLE = int(OPENING_Y)
LANE = frozenset(tiles_of((11, MIDDLE - 2, 7, 4)))  # the way from the opening to the fire
STONE_TILE: Tile = (11, MIDDLE + 1)  # where he stands when he rolls the stone; it comes from this side
HIS_TILE: Tile = (15, MIDDLE - 1)  # and later: on the far side of the way, so that his face is seen
CLUB_SIDE: Tile = (15, MIDDLE - 3)  # where he stands when he takes the club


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
    to_club = room_of_giant(CLUB_SIDE) | room_of_giant(HIS_TILE) | room_of_giant((HIS_TILE[0], HIS_TILE[1] - 1))
    return frozenset(wood) | (LANE if is_lane_busy(stage) else to_club if stage in ("home", "club") else frozenset())


def room_of_giant(tile: Tile) -> frozenset[Tile]:
    """The tiles that Polyphemus takes: he is more than twice as big as a man."""
    x, y = tile
    return frozenset({tile, (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)})

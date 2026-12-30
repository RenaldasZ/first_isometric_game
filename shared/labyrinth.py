"""The map of the labyrinth under the palace. # is a wall, o a pillar, and everybody can walk where nothing is drawn.

Every way is two tiles wide. The only door is in the left wall.
"""
from shared.world import GRID_HEIGHT, GRID_WIDTH, OUTSIDE, Area, Tile

WALL, PILLAR = "#", "o"
PLAN = (
    "########################################",
    "#     #     #              #           #",
    "#     #     #              #           #",
    "#  #  #  #  ####  #######  #  #######  #",
    "#  #     #        #     #     #  #     #",
    "#  #     #        #     #     #  #     #",
    "#  ################  #  #######  #  ####",
    "#  #     #     #     #           #     #",
    "#  #     #     #     #           #     #",
    "#  #  #  #  #  ##########  ####  ####  #",
    "#  #  #     #  #           #        #  #",
    "#  #  #     #  #           #        #  #",
    "#  #  #######  #  #  ##########  ####  #",
    "#        #     #  #  #              #  #",
    "#        #     #  #  #              #  #",
    "#  ####  #  ####  #  #    o    o    #  #",
    "#        #  #     #  #              #  #",
    "#        #  #     #  #              #  #",
    "#######  #  #  #  #  #              #  #",
    "#        #  #  #  #                 #  #",
    "#        #  #  #  #                 #  #",
    "#######  #  ####  #  #    o    o    #  #",
    "#        #  #     #  #              #  #",
    "#        #  #     #  #              #  #",
    "#  #  #  #  #  ######################  #",
    "#  #  #     #           #  #           #",
    "#  #  #     #           #  #           #",
    "#  ################  #  #  #  ##########",
    "#  #                 #     #        #  #",
    "#  #                 #     #        #  #",
    "#  #  #  #  #  #  ################  #  #",
    "#        #     #  #        #     #  #  #",
    "#        #     #  #        #     #  #  #",
    "#  #  #######  ####  ####  #     #  #  #",
    "#  #  #        #     #     #        #  #",
    "#  #  #        #     #     #        #  #",
    "#  #  #  #######  ####  ##########  #  #",
    "#     #                                #",
    "#     #                                #",
    "########################################",
)
WAY_OUT: Tile = (1, 19)  # right inside the door
DOORWAY: tuple[Tile, ...] = ((0, 19), (0, 20))  # in the wall; light comes through it, but nobody walks there
DARK_HALL: Area = (22, 13, 14, 11)  # the biggest room, with two ways in
DEEP_ROOM: Area = (28, 31, 5, 5)  # the farthest one, with a single way in
THESEUS_TILE: Tile = (30, 31)  # he sits there with his back to the far wall
THESEUS_PLACE = frozenset({THESEUS_TILE, (30, 32)})  # and his legs are on the second tile
STRAW = frozenset(  # the young people from Athens sit on it along the walls
    {(28, 31), (28, 32), (28, 33), (28, 34), (28, 35), (29, 35), (30, 35), (32, 31), (32, 32)}
)
CAMP: Tile = (31, 34)  # whoever has met Theseus comes to their senses here
PILLARS: tuple[Tile, ...] = tuple((x, y) for y, row in enumerate(PLAN) for x, sign in enumerate(row) if sign == PILLAR)

LABYRINTH_BLOCKED = frozenset(  # nobody can walk here
    {(x, y) for y, row in enumerate(PLAN) for x, sign in enumerate(row) if sign != " "} | OUTSIDE
)


def is_wall(x: int, y: int) -> bool:
    """Everything around the map is rock too."""
    return not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT) or PLAN[y][x] == WALL


def is_deep(tile: Tile) -> bool:
    """In the farthest room."""
    x, y, width, depth = DEEP_ROOM
    return x <= tile[0] < x + width and y <= tile[1] < y + depth

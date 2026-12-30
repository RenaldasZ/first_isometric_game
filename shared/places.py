"""The places of the world. Players see and meet only those who are in the same place."""
from dataclasses import dataclass

from shared.cave import CAVE_BLOCKED, CAVE_SPAWN
from shared.crete import CRETE_BLOCKED, CRETE_BOAT, CRETE_SPAWN, DIVE_TILE, PALACE_DOOR
from shared.forest import CAVE_DOOR, FOREST_BLOCKED, FOREST_BOAT, FOREST_SPAWN
from shared.seabed import RISE_TILE, SEABED_BLOCKED, SEABED_SPAWN
from shared.throne_hall import HALL_BLOCKED, HALL_DOOR, HALL_SPAWN
from shared.units import distance
from shared.world import BLOCKED_TILES, BOAT, GRID_WIDTH, SPAWN_TILE, WIDEST, Area, Direction, PlaceName, Tile, in_bounds, tiles_of

BOARD_DISTANCE = 1.5  # tiles from the boat
DOOR_DISTANCE = 1.5  # tiles from the opening of the cave, from the door of the palace, or from where players dive


@dataclass(frozen=True)
class Door:
    """A way to another place on foot."""

    tile: Tile  # in front of it
    way_in: Direction  # where those look who come from there
    leads_to: PlaceName


@dataclass(frozen=True)
class Place:
    name: PlaceName
    spawn: Tile  # where players appear
    boat: Area | None  # it takes them over the sea
    blocked: frozenset[Tile]  # nobody can walk here
    door: Door | None = None
    dive: Door | None = None  # down into the sea, or up out of it
    width: int = GRID_WIDTH

    def is_free(self, tile: Tile) -> bool:
        return in_bounds(tile) and tile not in self.blocked

    def is_by_boat(self, tile: Tile) -> bool:
        return self.boat is not None and min(distance(tile, part) for part in tiles_of(self.boat)) <= BOARD_DISTANCE

    def is_by_door(self, tile: Tile) -> bool:
        return _is_near(tile, self.door)

    def is_by_dive(self, tile: Tile) -> bool:
        return _is_near(tile, self.dive)


def _is_near(tile: Tile, door: Door | None) -> bool:
    return door is not None and distance(tile, door.tile) <= DOOR_DISTANCE


ISLAND = Place("island", SPAWN_TILE, BOAT, BLOCKED_TILES)
FOREST = Place("forest", FOREST_SPAWN, FOREST_BOAT, FOREST_BLOCKED, Door(CAVE_DOOR, "down", "cave"), width=WIDEST)
CAVE = Place("cave", CAVE_SPAWN, None, CAVE_BLOCKED, Door(CAVE_SPAWN, "right", "forest"))
CRETE = Place("crete", CRETE_SPAWN, CRETE_BOAT, CRETE_BLOCKED, Door(PALACE_DOOR, "down", "throne"), Door(DIVE_TILE, "up", "seabed"))
THRONE_HALL = Place("throne", HALL_SPAWN, None, HALL_BLOCKED, Door(HALL_DOOR, "up", "crete"))
SEABED = Place("seabed", SEABED_SPAWN, None, SEABED_BLOCKED, dive=Door(RISE_TILE, "up", "crete"))
PLACES: dict[PlaceName, Place] = {place.name: place for place in (ISLAND, FOREST, CAVE, CRETE, THRONE_HALL, SEABED)}


def other_side(place: PlaceName, knows_crete: bool = False) -> PlaceName:
    """Where the boat sails from here. Whoever has been in Crete sails around: island, forest, Crete and the island again."""
    if place == "island":
        return "forest"
    return "crete" if place == "forest" and knows_crete else "island"

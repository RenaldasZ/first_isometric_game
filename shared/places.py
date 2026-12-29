"""The places of the world. Players see and meet only those who are in the same place."""
from dataclasses import dataclass

from shared.cave import CAVE_BLOCKED, CAVE_SPAWN
from shared.forest import CAVE_DOOR, FOREST_BLOCKED, FOREST_BOAT, FOREST_SPAWN
from shared.units import distance
from shared.world import BLOCKED_TILES, BOAT, GRID_WIDTH, SPAWN_TILE, WIDEST, Area, Direction, PlaceName, Tile, in_bounds, tiles_of

BOARD_DISTANCE = 1.5  # tiles from the boat
DOOR_DISTANCE = 1.5  # tiles from the opening of the cave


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
    width: int = GRID_WIDTH

    def is_free(self, tile: Tile) -> bool:
        return in_bounds(tile) and tile not in self.blocked

    def is_by_boat(self, tile: Tile) -> bool:
        return self.boat is not None and min(distance(tile, part) for part in tiles_of(self.boat)) <= BOARD_DISTANCE

    def is_by_door(self, tile: Tile) -> bool:
        return self.door is not None and distance(tile, self.door.tile) <= DOOR_DISTANCE


ISLAND = Place("island", SPAWN_TILE, BOAT, BLOCKED_TILES)
FOREST = Place("forest", FOREST_SPAWN, FOREST_BOAT, FOREST_BLOCKED, Door(CAVE_DOOR, "down", "cave"), WIDEST)
CAVE = Place("cave", CAVE_SPAWN, None, CAVE_BLOCKED, Door(CAVE_SPAWN, "right", "forest"))
PLACES: dict[PlaceName, Place] = {place.name: place for place in (ISLAND, FOREST, CAVE)}


def other_side(place: PlaceName) -> PlaceName:
    """Where the boat sails from here."""
    return "forest" if place == "island" else "island"

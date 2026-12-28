"""The places of the world. Players see and meet only those who are in the same place."""
from dataclasses import dataclass

from shared.forest import FOREST_BLOCKED, FOREST_BOAT, FOREST_SPAWN
from shared.units import distance
from shared.world import BLOCKED_TILES, BOAT, SPAWN_TILE, Area, PlaceName, Tile, in_bounds, tiles_of

BOARD_DISTANCE = 1.5  # tiles from the boat


@dataclass(frozen=True)
class Place:
    name: PlaceName
    spawn: Tile  # where players appear
    boat: Area  # it takes them to the other place
    blocked: frozenset[Tile]  # nobody can walk here

    def is_free(self, tile: Tile) -> bool:
        return in_bounds(tile) and tile not in self.blocked

    def is_by_boat(self, tile: Tile) -> bool:
        return min(distance(tile, part) for part in tiles_of(self.boat)) <= BOARD_DISTANCE


ISLAND = Place("island", SPAWN_TILE, BOAT, BLOCKED_TILES)
FOREST = Place("forest", FOREST_SPAWN, FOREST_BOAT, FOREST_BLOCKED)
PLACES: dict[PlaceName, Place] = {place.name: place for place in (ISLAND, FOREST)}


def other_side(place: PlaceName) -> PlaceName:
    """Where the boat sails from here."""
    return "forest" if place == "island" else "island"

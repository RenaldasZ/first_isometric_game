"""The places of the world. Players see and meet only those who are in the same place."""
from dataclasses import dataclass

from shared.bull_yard import LABYRINTH_WAY, YARD_BLOCKED, YARD_DOOR, YARD_SPAWN
from shared.cave import CAVE_BLOCKED, CAVE_SPAWN
from shared.crete import CRETE_BLOCKED, CRETE_BOAT, CRETE_SPAWN, DIVE_TILE, PALACE_DOOR
from shared.forest import CAVE_DOOR, FOREST_BLOCKED, FOREST_BOAT, FOREST_SPAWN
from shared.labyrinth import CAMP, LABYRINTH_BLOCKED, STRAW, THESEUS_PLACE, WAY_OUT
from shared.seabed import RISE_TILE, SEABED_BLOCKED, SEABED_SPAWN
from shared.throne_hall import HALL_BLOCKED, HALL_DOOR, HALL_SPAWN, YARD_WAY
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
    doors: tuple[Door, ...] = ()
    dive: Door | None = None  # down into the sea, or up out of it
    width: int = GRID_WIDTH
    camp: Tile | None = None  # those who have already met Theseus appear by him

    def is_free(self, tile: Tile) -> bool:
        return in_bounds(tile) and tile not in self.blocked

    def is_by_boat(self, tile: Tile) -> bool:
        return self.boat is not None and min(distance(tile, part) for part in tiles_of(self.boat)) <= BOARD_DISTANCE

    def door_by(self, tile: Tile) -> Door | None:
        """The one that is near enough to go through."""
        return next((door for door in self.doors if _is_near(tile, door)), None)

    def way_from(self, place: PlaceName) -> Door | None:
        """Where those come in who were in that other place. None = they come only by boat."""
        ways = (*self.doors, self.dive) if self.dive else self.doors
        return next((way for way in ways if way.leads_to == place), None)

    def is_by_dive(self, tile: Tile) -> bool:
        return _is_near(tile, self.dive)


def _is_near(tile: Tile, door: Door | None) -> bool:
    return door is not None and distance(tile, door.tile) <= DOOR_DISTANCE


ISLAND = Place("island", SPAWN_TILE, BOAT, BLOCKED_TILES)
FOREST = Place("forest", FOREST_SPAWN, FOREST_BOAT, FOREST_BLOCKED, (Door(CAVE_DOOR, "down", "cave"),), width=WIDEST)
CAVE = Place("cave", CAVE_SPAWN, None, CAVE_BLOCKED, (Door(CAVE_SPAWN, "right", "forest"),))
CRETE = Place("crete", CRETE_SPAWN, CRETE_BOAT, CRETE_BLOCKED, (Door(PALACE_DOOR, "down", "throne"),), Door(DIVE_TILE, "up", "seabed"))
THRONE_HALL = Place("throne", HALL_SPAWN, None, HALL_BLOCKED, (Door(HALL_DOOR, "up", "crete"), Door(YARD_WAY, "left", "yard")))
YARD = Place("yard", YARD_SPAWN, None, YARD_BLOCKED, (Door(YARD_DOOR, "right", "throne"), Door(LABYRINTH_WAY, "down", "labyrinth")))
LABYRINTH = Place("labyrinth", WAY_OUT, None, LABYRINTH_BLOCKED | THESEUS_PLACE | STRAW, (Door(WAY_OUT, "right", "yard"),), camp=CAMP)
SEABED = Place("seabed", SEABED_SPAWN, None, SEABED_BLOCKED, dive=Door(RISE_TILE, "up", "crete"))
PLACES: dict[PlaceName, Place] = {place.name: place for place in (ISLAND, FOREST, CAVE, CRETE, THRONE_HALL, YARD, LABYRINTH, SEABED)}


def other_side(place: PlaceName, knows_crete: bool = False) -> PlaceName:
    """Where the boat sails from here. Whoever has been in Crete sails around: island, forest, Crete and the island again."""
    if place == "island":
        return "forest"
    return "crete" if place == "forest" and knows_crete else "island"

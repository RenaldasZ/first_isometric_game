from ursina import Entity, Vec3

from client.core.unit import Unit
from client.world.character import FEATHER_TAKEN, GATHERED_AT, Character
from client.world.cleanup import set_enabled
from client.world.directions import rotation_along
from client.world.feathers import STANDING_FEATHER, make_feather
from client.world.shapes import to_3d
from shared.forest import FEATHERS
from shared.quests import Quest
from shared.units import distance
from shared.world import Tile

NEAR = 1.6  # tiles: from here the player steps to the feather without being told exactly where


class FeatherWork(Entity):
    """The feathers of cranes by the stream, and the one that the player goes to take."""

    def __init__(self) -> None:
        super().__init__()
        self.feathers = [make_feather(self) for _ in FEATHERS]
        self.chosen: int | None = None  # the player clicked it: walk there and take it
        for feather, thing in enumerate(self.feathers):
            thing.position = self.place_of(feather)
            thing.rotation = rotation_along(_seen_from_right(STANDING_FEATHER))

    @staticmethod
    def place_of(feather: int) -> Vec3:
        return to_3d(*FEATHERS[feather]) + _seen_from_right(GATHERED_AT)

    def refresh(self, quest: Quest, gatherer: Character | None) -> None:
        """gatherer is the figure of the local player."""
        if self.chosen is not None and not quest.can_gather(self.chosen):
            self.chosen = None
        for feather, thing in enumerate(self.feathers):
            is_being_taken = (
                quest.feathers[feather] and gatherer and gatherer.unit.tile == FEATHERS[feather] and gatherer.feather_time < FEATHER_TAKEN
            )
            set_enabled(thing, quest.can_gather(feather) or bool(is_being_taken))

    # --- What the player can take ---

    @staticmethod
    def nearest(player: Unit, quest: Quest) -> int | None:
        left = [i for i in range(len(FEATHERS)) if quest.can_gather(i)]
        return min(left, key=lambda i: distance(player.tile, FEATHERS[i]), default=None)

    @staticmethod
    def feather_at(tile: Tile | None, quest: Quest) -> int | None:
        """It sticks out between two tiles, so both are good for the mouse."""
        return next((i for i, (x, y) in enumerate(FEATHERS) if tile in ((x, y), (x + 1, y)) and quest.can_gather(i)), None)

    def feather_in_reach(self, player: Unit, quest: Quest) -> int | None:
        nearest = self.nearest(player, quest)
        return None if nearest is None or distance(player.tile, FEATHERS[nearest]) > NEAR else nearest

    def is_ready_to_gather(self, player: Unit) -> bool:
        """The player has come to the chosen feather."""
        return self.chosen is not None and player.tile == FEATHERS[self.chosen]


def _seen_from_right(way: Vec3) -> Vec3:
    """The player looks to the right side of the map, so what is ahead of them is there."""
    return Vec3(way.z, way.y, -way.x)

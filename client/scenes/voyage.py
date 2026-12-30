"""Sailing between the island and the forest."""
from client.core.unit import Unit
from client.scenes.passage import Passage
from shared.places import Place, other_side
from shared.quests import Quest
from shared.world import PlaceName, Tile


class Voyage(Passage):
    key_hint = {"forest": "E: plaukti į mišką", "island": "E: plaukti į salą"}
    words = {"forest": "Valtis plaukia į mišką...", "island": "Valtis plaukia į salą..."}

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        return quest.can_sail and place.is_by_boat(player.tile)

    def leads_to(self, place: Place) -> PlaceName:
        return other_side(place.name)

    def tile_of(self, place: Place) -> Tile:
        """The middle of the boat."""
        x, y, width, height = place.boat
        return x + width // 2, y + height // 2

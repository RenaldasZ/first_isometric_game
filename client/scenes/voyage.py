"""Sailing from one shore to another. The first way to Crete is in departure.py."""
from client.core.unit import Unit
from client.scenes.passage import Passage
from shared.places import Place, other_side
from shared.quests import Quest
from shared.world import PlaceName, Tile


class Voyage(Passage):
    key_hint = {"forest": "E: plaukti į mišką", "island": "E: plaukti į salą", "crete": "E: plaukti į Kretą"}
    words = {"forest": "Valtis plaukia į mišką...", "island": "Valtis plaukia į salą...", "crete": "Valtis plaukia į Kretą..."}

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        return quest.can_sail and not quest.can_go_home and place.is_by_boat(player.tile)  # see homeward.py

    def leads_to(self, player: Unit, place: Place, quest: Quest) -> PlaceName:
        return other_side(place.name, quest.has_departed)

    def tile_of(self, place: Place) -> Tile:
        """The middle of the boat."""
        x, y, width, height = place.boat
        return x + width // 2, y + height // 2

"""The opening of the cave and the door of the palace: in and out."""
from client.core.unit import Unit
from client.scenes.passage import Passage
from shared.places import Place
from shared.quests import Quest
from shared.world import PlaceName, Tile


class Doorway(Passage):
    dark_time = 1.0
    key_hint = {"cave": "E: eiti į olą", "forest": "E: išeiti į pievą", "throne": "E: eiti į rūmus", "crete": "E: išeiti į kiemą"}

    is_shut = False  # by a stone, or somebody big is just coming in

    def is_open(self, place: Place, quest: Quest) -> bool:
        return place.door is not None and not self.is_shut and quest.after_door(place.door.leads_to) != quest

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        return self.is_open(place, quest) and place.is_by_door(player.tile)

    def leads_to(self, place: Place, quest: Quest) -> PlaceName:
        return place.door.leads_to

    def tile_of(self, place: Place) -> Tile:
        return place.door.tile

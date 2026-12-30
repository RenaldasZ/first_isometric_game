"""The opening of the cave and the door of the palace: in and out."""
from client.core.unit import Unit
from client.scenes.passage import Passage
from shared.places import Door, Place
from shared.quests import Quest
from shared.world import PlaceName


class Doorway(Passage):
    dark_time = 1.0
    key_hint = {"cave": "E: eiti į olą", "forest": "E: išeiti į pievą", "throne": "E: eiti į rūmus", "crete": "E: išeiti į kiemą", "yard": "E: eiti į vidinį kiemą", "labyrinth": "E: eiti į labirintą"}

    is_shut = False  # by a stone, or somebody big is just coming in

    def is_open(self, door: Door, quest: Quest) -> bool:
        return not self.is_shut and quest.after_door(door.leads_to) != quest

    def is_near(self, player: Unit, place: Place, quest: Quest) -> bool:
        door = place.door_by(player.tile)
        return door is not None and self.is_open(door, quest)

    def leads_to(self, player: Unit, place: Place, quest: Quest) -> PlaceName:
        return place.door_by(player.tile).leads_to

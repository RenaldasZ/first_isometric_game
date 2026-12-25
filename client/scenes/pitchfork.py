from ursina import Entity, Vec3, camera, time

from client.core.unit import Unit
from client.world.character import GRAB_TIME, TAKE_TIME
from client.world.shapes import to_3d
from client.world.weapons import make_pitchfork
from shared.quests import HayQuest, can_take_pitchfork
from shared.world import PITCHFORK_TILE


class Pitchfork(Entity):
    """The pitchfork that leans on Aithra's house until the player takes it."""

    HEIGHT = 1.8

    def __init__(self) -> None:
        super().__init__(position=to_3d(*PITCHFORK_TILE) + Vec3(0.05, 0, -0.45))
        fork = make_pitchfork(self)
        fork.scale = 0.92
        fork.y = 0.72
        fork.rotation_y = camera.rotation_y  # the prongs are easy to see from here
        self.rotation = (6, 0, 5)
        self.is_awaited = False  # the player clicked it and is on the way
        self.was_taken = True  # until the server says otherwise
        self.taken_time = 99.0  # seconds since the player took it

    def refresh(self, quest: HayQuest) -> None:
        self.taken_time += time.dt
        if quest.has_pitchfork and not self.was_taken:
            self.taken_time = 0.0
        self.was_taken = quest.has_pitchfork
        self.enabled = not quest.has_pitchfork or self.taken_time < GRAB_TIME + 0.05
        if quest.stage != "fetching":
            self.is_awaited = False

    @property
    def is_being_taken(self) -> bool:
        """The hands are busy now."""
        return self.taken_time < TAKE_TIME

    def is_ready_to_take(self, player: Unit) -> bool:
        return self.is_awaited and self.is_near(player) and not player.is_moving

    @staticmethod
    def is_near(player: Unit) -> bool:
        return can_take_pitchfork(player.tile)

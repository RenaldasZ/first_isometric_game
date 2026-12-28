import random
from collections.abc import Iterable

from ursina import Entity, Vec3, color, time

from client.core.unit import Unit
from client.world.character import SHELL_SOUNDS, Character
from client.world.cleanup import set_enabled
from client.world.effects import SPLASH, Flying, Wave
from client.world.meshes import MeshBuilder
from client.world.pieces import add_rock
from client.world.shaders import stone_shader
from client.world.shapes import to_3d
from client.world.shell import ON_THE_STONE, make_shell
from client.world.terrain import WATER_LEVEL
from shared.quests import can_reach_shell
from shared.units import distance
from shared.world import SHELL_TILE, Tile

ANSWER_TIME = 7.0  # seconds after the blow in which a cyclops has surely come
SEA_ANSWERS = ((11, 18), (-9, -4))  # x and y of the water that stirs, where the cyclops will come from


class Seashell(Entity):
    """The seashell on a stone by the sea. Whoever blows into it calls a cyclops."""

    HEIGHT = 1.1

    def __init__(self) -> None:
        super().__init__(position=to_3d(*SHELL_TILE))
        stones, rng = MeshBuilder(), random.Random(4)
        for place, size in ((Vec3(0, 0.12, 0), 0.40), (Vec3(0.03, 0.42, 0), 0.31), (Vec3(0, 0.63, 0.02), 0.24)):
            add_rock(stones, rng, place, size, sides=14)
        Entity(parent=self, model=stones.build(), shader=stone_shader)
        self.shell = make_shell(self)
        self.shell.position = ON_THE_STONE - self.position
        self.shell.rotation = (0, 20, 78)  # lies on its side
        self.is_awaited = False  # the player clicked it and is on the way
        self.blown_at: float | None = None  # when the local player did it; None: does not know yet where it is
        self._heard: set[Character] = set()  # those whose blow was already shown

    def refresh(self, characters: Iterable[Character]) -> None:
        """Someone may hold the shell right now."""
        characters = list(characters)
        set_enabled(self.shell, not any(character.has_shell for character in characters))
        blowing = {c for c in characters if c.has_shell and c.shell_time >= SHELL_SOUNDS}
        for character in blowing - self._heard:
            self._sound(character)
        self._heard = blowing

    @staticmethod
    def _sound(character: Character) -> None:
        """Rings in the air, and the sea stirs."""
        mouth = character.position + Vec3(0, character.height * 0.9, 0)
        for i in range(6):
            Wave(mouth, 3.2, 0.9, color.rgb(1, 1, 1), 0.35, in_air=True, delay=i * 0.18)
        (left, right), (far, near) = SEA_ANSWERS
        for i in range(9):
            place = to_3d(random.uniform(left, right), random.uniform(far, near), WATER_LEVEL + 0.03)
            Wave(place, random.uniform(1.0, 2.2), 1.6, color.rgb(1, 1, 1), 0.5, delay=0.5 + i * 0.2)
            if i % 3 == 0:
                Flying(SPLASH, place)

    @property
    def is_answering(self) -> bool:
        """The player has just blown into it, and the cyclops is on his way."""
        return self.blown_at is not None and time.monotonic() < self.blown_at + ANSWER_TIME

    def is_ready_to_blow(self, player: Unit) -> bool:
        return self.is_awaited and can_reach_shell(player.tile) and not player.is_moving

    @staticmethod
    def is_near(player: Unit) -> bool:
        return distance(player.tile, SHELL_TILE) < 2

    @staticmethod
    def nearest_place(player: Unit) -> Tile:
        """Where to stand: from a corner the hand would not reach the shell."""
        x, y = SHELL_TILE
        sides = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
        return min(sides, key=lambda tile: distance(tile, player.tile))

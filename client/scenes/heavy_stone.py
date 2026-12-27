import random
from collections.abc import Iterable
from math import sin

from ursina import Entity, Vec3, time

from client.core.unit import Unit
from client.world.boulder import make_boulder
from client.world.character import STRAINS_UNTIL, Character
from client.world.effects import STEP_DUST, Flying
from client.world.shaders import stone_shader
from shared.quests import HEAVE_TIME, can_reach_stone
from shared.units import distance
from shared.world import HEAVE_TILE, STONE

TREMBLES = 0.006  # tiles
DUST_EVERY = 0.45  # seconds
GIVES_UP_TIME = 3.0  # seconds after an attempt in which the screen says that the stone is too heavy


class HeavyStone(Entity):
    """The stone in the west of the island. Nobody is strong enough to lift it yet."""

    HEIGHT = 1.5
    HALF_WIDTH = 1.3

    def __init__(self) -> None:
        x, y, width, height = STONE
        self.place = Vec3(x + width / 2, 0, -(y + height / 2))
        super().__init__(position=self.place, model=make_boulder(), shader=stone_shader)
        self.is_awaited = False  # the player clicked it and is on the way
        self.tried_at: float | None = None  # when the local player began to lift it
        self._next_dust = 0.0

    def refresh(self, characters: Iterable[Character]) -> None:
        """While somebody tries, it trembles and dust falls from it, but it stays where it is."""
        strength = max((c.strain for c in characters), default=0.0)
        now = time.monotonic()
        self.position = self.place + Vec3(sin(now * 71), 0, sin(now * 53)) * TREMBLES * strength
        if strength > 0.5 and now >= self._next_dust:
            self._next_dust = now + DUST_EVERY
            Flying(STEP_DUST, self.place + Vec3(random.uniform(-1.1, 1.1), 0.05, random.uniform(-1.0, -0.8)))

    @property
    def is_being_lifted(self) -> bool:
        """By the local player."""
        return self.tried_at is not None and time.monotonic() < self.tried_at + HEAVE_TIME

    @property
    def was_too_heavy(self) -> bool:
        """The local player has just given up."""
        return self.tried_at is not None and 0 <= time.monotonic() - self.tried_at - STRAINS_UNTIL < GIVES_UP_TIME

    def is_ready_to_lift(self, player: Unit) -> bool:
        return self.is_awaited and can_reach_stone(player.tile) and not player.is_moving

    @staticmethod
    def is_near(player: Unit) -> bool:
        return distance(player.tile, HEAVE_TILE) < 2

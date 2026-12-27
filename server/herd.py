"""The wild boars in the southern meadows. They are here while somebody on the island has to grow stronger.

They leave everyone alone who does not hit them. In place of a beaten one, another comes after a while,
and never right before somebody's eyes.
"""
import random
from math import inf

from server.boar import Boar
from server.world import Unit, World
from shared.levels import BOAR_XP, xp_for_fight
from shared.units import distance
from shared.world import Tile

HOMES: tuple[Tile, ...] = (  # far from Aithra, the garden, the hay and the place where players appear
    (6, 30), (11, 32), (6, 36), (15, 36), (32, 35), (36, 31), (35, 25), (20, 37),
)
HERD_SIZE = 5
BODY_TIME = 10.0  # seconds a beaten one lies on the ground
RETURN_TIME = 25.0  # seconds until another one comes
OUT_OF_SIGHT = 11.0  # tiles from every player
PATIENCE = 30.0  # seconds; if players are everywhere, it comes anyway


class Herd:
    def __init__(self, world: World) -> None:
        self.world = world
        self.boars: list[Boar] = []
        self.bodies: dict[str, float] = {}  # ids of beaten ones, and when they disappear
        self.missing: list[float] = []  # for every boar that has to come: when

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just got their reward."""
        self._remove_bodies(now)
        is_wanted = any(unit.quest.meets_boars for unit in self.world.units.values())
        if not is_wanted:
            self._leave()
        elif not self.boars and not self.missing:
            self.missing = [now] * HERD_SIZE
        self._come(now)

        winners = []
        for boar in list(self.boars):
            boar.think(now)
            if not boar.unit.is_alive:
                self.boars.remove(boar)
                self.bodies[boar.unit.id] = now + BODY_TIME
                self.missing.append(now + RETURN_TIME)
                winners += self._reward(boar.unit)
        return winners

    def _come(self, now: float) -> None:
        for time in sorted(self.missing):
            if now < time:
                return
            home = self._choose_home(may_be_seen=now >= time + PATIENCE)
            if not home:
                return
            self.missing.remove(time)
            unit = Unit("boar", home=home, respawn_time=inf)
            self.boars.append(Boar(self.world, self.world.add(unit)))

    def _choose_home(self, may_be_seen: bool) -> Tile | None:
        taken = {boar.unit.home for boar in self.boars}
        players = [unit.position for unit in self.world.units.values() if unit.kind == "player"]
        free = {
            home: min((distance(home, player) for player in players), default=inf)
            for home in HOMES if home not in taken
        }
        hidden = [home for home, away in free.items() if away >= OUT_OF_SIGHT]
        if hidden:
            return random.choice(hidden)
        return max(free, key=free.get) if may_be_seen else None

    def _leave(self) -> None:
        """Nobody needs them any more. Those who fight stay until the end."""
        self.missing = []
        for boar in list(self.boars):
            if not boar.is_angry and not boar.unit.hit_by:
                self.boars.remove(boar)
                self.world.remove(boar.unit.id)

    def _remove_bodies(self, now: float) -> None:
        for unit_id, time in list(self.bodies.items()):
            if now >= time:
                del self.bodies[unit_id]
                self.world.remove(unit_id)

    def _reward(self, fallen: Unit) -> list[Unit]:
        winners = [unit for unit in self.world.units.values() if unit.id in fallen.lost_to]
        for unit in winners:
            self.world.give_xp(unit, xp_for_fight(fallen.lost_to[unit.id], fallen.stats.max_hp, BOAR_XP))
        return winners

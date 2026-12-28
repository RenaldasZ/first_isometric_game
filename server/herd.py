"""The wild boars in the southern meadows. They are here while somebody on the island has to grow stronger.

They leave everyone alone who does not hit them. In place of a beaten one, another comes after a while,
and never right before somebody's eyes.

Their leader walks in from the southern edge of the island for those who have got a new weapon.
"""
import random
from math import inf

from server.boar import Boar
from server.boar_leader import BoarLeader
from server.world import Unit, World
from shared.levels import BOAR_XP, LEADER_XP, xp_for_fight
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

LEADER_HOME: Tile = (15, 31)  # an open meadow
LEADER_COMES_FROM: tuple[Tile, ...] = ((15, 39), (24, 39), (3, 39))  # the first one where nobody sees him
LEADER_TIME = 6.0  # seconds from the moment when somebody needs him until he comes
LEADER_BODY_TIME = 45.0  # there is something to find on it
FEAR = 6.0  # tiles; other boars do not live nearer to him
HELPERS = 2  # how many come when he calls


class Herd:
    def __init__(self, world: World) -> None:
        self.world = world
        self.boars: list[Boar] = []
        self.bodies: dict[str, float] = {}  # ids of beaten ones, and when they disappear
        self.missing: list[float] = []  # for every boar that has to come: when
        self.leader: BoarLeader | None = None  # also while he lies beaten
        self.leader_comes_at: float | None = None  # None while nobody needs him

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just got their reward."""
        self._remove_bodies(now)
        is_wanted = any(unit.quest.meets_boars for unit in self.world.units.values())
        if not is_wanted:
            self._leave()
        elif not self.boars and not self.missing:
            self.missing = [now] * HERD_SIZE
        self._come(now)

        winners = self._think_of_leader(now)
        for boar in list(self.boars):
            boar.think(now)
            if not boar.unit.is_alive:
                self.boars.remove(boar)
                self.bodies[boar.unit.id] = now + BODY_TIME
                self.missing.append(now + RETURN_TIME)
                winners += self._reward(boar.unit, BOAR_XP)
        return winners

    # --- The leader ---

    def _think_of_leader(self, now: float) -> list[Unit]:
        leader = self.leader
        if not leader:
            self._wait_for_leader(now)
        elif leader.unit.is_alive:
            leader.think(now)
            if leader.is_calling:
                leader.is_calling = False
                self._send_help(leader.unit)
        elif leader.unit.id not in self.bodies:
            self.bodies[leader.unit.id] = now + LEADER_BODY_TIME
            winners = self._reward(leader.unit, LEADER_XP)
            for unit in winners:
                unit.quest = unit.quest.after_beating_leader()
            return winners
        return []

    def _wait_for_leader(self, now: float) -> None:
        if not any(unit.quest.awaits_leader for unit in self.world.units.values()):
            self.leader_comes_at = None
        elif self.leader_comes_at is None:
            self.leader_comes_at = now + LEADER_TIME
        elif now >= self.leader_comes_at:
            hidden = [tile for tile in LEADER_COMES_FROM if self._nearest_player(tile) >= OUT_OF_SIGHT]
            if hidden or now >= self.leader_comes_at + PATIENCE:
                tile = hidden[0] if hidden else max(LEADER_COMES_FROM, key=self._nearest_player)
                unit = Unit("boar_leader", home=LEADER_HOME, respawn_time=inf, appears_at=tile)
                self.leader = BoarLeader(self.world, self.world.add(unit))
                self._make_room()

    def _make_room(self) -> None:
        """The boars that live too near to the leader go away."""
        for boar in self.boars:
            if not boar.is_angry and distance(boar.unit.home, LEADER_HOME) < FEAR:
                boar.unit.home = self._choose_home(may_be_seen=True) or boar.unit.home

    def _send_help(self, leader: Unit) -> None:
        """The nearest boars that nobody fights with. If there are too few of them, new ones come."""
        calm = [boar for boar in self.boars if self._is_calm(boar)]
        calm.sort(key=lambda boar: distance(boar.unit.position, leader.position))
        helpers = calm[:HELPERS]
        while len(helpers) < HELPERS and (home := self._choose_home(may_be_seen=True)):
            helpers.append(self._add_boar(home))
            if self.missing:
                self.missing.remove(max(self.missing))
        for boar in helpers:
            boar.help(leader)

    # --- Coming and going ---

    def _come(self, now: float) -> None:
        for time in sorted(self.missing):
            if now < time:
                return
            home = self._choose_home(may_be_seen=now >= time + PATIENCE)
            if not home:
                return
            self.missing.remove(time)
            self._add_boar(home)

    def _add_boar(self, home: Tile) -> Boar:
        boar = Boar(self.world, self.world.add(Unit("boar", home=home, respawn_time=inf)))
        self.boars.append(boar)
        return boar

    def _choose_home(self, may_be_seen: bool) -> Tile | None:
        taken = {boar.unit.home for boar in self.boars}
        if self.leader:
            taken |= {home for home in HOMES if distance(home, LEADER_HOME) < FEAR}
        free = {home: self._nearest_player(home) for home in HOMES if home not in taken}
        hidden = [home for home, away in free.items() if away >= OUT_OF_SIGHT]
        if hidden:
            return random.choice(hidden)
        return max(free, key=free.get, default=None) if may_be_seen else None

    def _nearest_player(self, tile: Tile) -> float:
        """How far he is from this tile."""
        players = [unit.position for unit in self.world.units.values() if unit.kind == "player"]
        return min((distance(tile, player) for player in players), default=inf)

    def _leave(self) -> None:
        """Nobody needs them any more. Those who fight stay until the end."""
        self.missing = []
        for boar in list(self.boars):
            if self._is_calm(boar):
                self.boars.remove(boar)
                self.world.remove(boar.unit.id)
        if self.leader and self.leader.unit.is_alive and self._is_calm(self.leader):
            self.world.remove(self.leader.unit.id)
            self.leader = None

    @staticmethod
    def _is_calm(boar: Boar) -> bool:
        return not boar.is_angry and not boar.unit.hit_by

    def _remove_bodies(self, now: float) -> None:
        for unit_id, time in list(self.bodies.items()):
            if now >= time:
                del self.bodies[unit_id]
                self.world.remove(unit_id)
                if self.leader and self.leader.unit.id == unit_id:
                    self.leader = None

    def _reward(self, fallen: Unit, xp: int) -> list[Unit]:
        winners = [unit for unit in self.world.units.values() if unit.id in fallen.lost_to]
        for unit in winners:
            self.world.give_xp(unit, xp_for_fight(fallen.lost_to[unit.id], fallen.stats.max_hp, xp))
        return winners

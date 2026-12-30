"""Lycaon, the leader of the wolves. He comes last, when his whole pack is beaten, and he fights alone.

From far away he leaps, two times in a row, and then he has to catch his breath. Near a player he also bites, or stands
up on his hind legs like a man and falls on the ground with all his weight. When half of his HP is left, he leaps
three times in a row. Beaten, he does not die: he lies and looks into the depth of the forest, and leaves unseen.
"""
import random
from dataclasses import replace
from math import inf

from server.charger import STROLL_DISTANCE, Charger
from server.world import REST_BEFORE_HEALING, Unit, World
from shared.forest import WOLF_DEN
from shared.levels import LYCAON_XP
from shared.units import CHARGING, LYCAON_HP_FOR_EACH_HELPER, SLAM_DELAY, distance, in_reach
from shared.world import Tile

COMES_FROM: tuple[Tile, ...] = ((22, 39), (39, 16), (38, 39))  # far from the den; the first one where nobody sees him
COMES_AFTER = 4.0  # seconds of silence after the last wolf has fallen
HOWL_TIME = 6.5  # seconds he stands and howls before he comes
GUARDS = 13.0  # tiles from the den; whoever goes farther away is safe
OUT_OF_SIGHT = 11.0  # tiles from every player
BODY_TIME = 15.0  # seconds he lies there at least

LOOKS_FROM = 4.0  # tiles; there he stops and looks at the player before the first attack
LOOK_TIME = 1.6  # seconds
RUNS_FROM = 9.0  # tiles; from there until LOOKS_FROM he comes slowly
LEAPS_FROM = 6.0  # tiles; from farther away he runs closer first
SLAMS_FROM = 2.4  # a little less than SLAM_REACH
GROWL_TIME = 0.5  # seconds until he chooses the line
AFTER_SLAM, AFTER_BITE = 1.4, 0.9  # seconds more than the attack itself
ANGRY_BELOW = 0.5  # share of HP
ANGRY_LEAPS = 3  # in a row


class Lycaon(Charger):
    stops_before = 1.4  # his body is longer
    after_hit = 1.1

    def __init__(self, world: World, unit: Unit) -> None:
        super().__init__(world, unit)
        self.aims_at: str | None = None  # the player for whom he is ready to leap
        self.last_attack = ""
        self.has_looked = False  # at somebody, in this fight
        self.most_foes = 1  # who have fought with him at the same time

    def think(self, now: float) -> None:
        if self.notice_push(now):
            self.aims_at = None
        if self.charge:
            self.run(now)
            return
        if self.is_busy(now):
            return
        self._choose_foes()
        foes = self.world.foes_of(self.unit)
        if foes:
            self.unit.next_heal_at = now + REST_BEFORE_HEALING  # his wounds do not heal before the fight ends
            self._grow_stronger(len(foes))
            nearest = min(foes, key=lambda foe: distance(foe.position, self.unit.position))
            self._fight(next((foe for foe in foes if foe.id == self.aims_at), nearest), now)
        else:
            self._rest(now)

    def _choose_foes(self) -> None:
        """Those who have beaten his wolves, and those who help them, but only near the den."""
        near = {
            player.id: player for player in self.world.units.values()
            if player.kind == "player" and player.is_alive and distance(player.position, WOLF_DEN) <= GUARDS
        }
        self.unit.hit_by.intersection_update(near)
        hunted = {i for i, player in near.items() if player.quest.awaits_lycaon or i in self.unit.hit_by}
        if hunted != self.unit.came_for:
            self.world.hunt(self.unit, hunted)

    def _grow_stronger(self, foes: int) -> None:
        if foes > self.most_foes:
            self.most_foes = foes
            self.world.strengthen(self.unit, LYCAON_HP_FOR_EACH_HELPER * (foes - 1))

    # --- The fight ---

    def _fight(self, foe: Unit, now: float) -> None:
        away = distance(self.unit.position, foe.position)
        end = self.end_of_charge(foe.position)
        if self.aims_at:
            self.aims_at = None
            if end:
                self.start_charge(end, now)
                return
        if not self.has_looked:
            if away > LOOKS_FROM:
                self.step_toward(foe.position, now, "run" if away > RUNS_FROM else "trot")
            elif now >= self.arrives_at:
                self.has_looked = True
                self.busy_until = now + LOOK_TIME
                self.world.scrape(self.unit, foe)
            return
        if self.charges_made and end:  # the next leap of the same row, without a growl
            self.start_charge(end, now)
            return
        attacks = self._possible_attacks(foe, away, end)
        if not attacks:
            self.step_toward(foe.position, now, "run")
        elif now >= self.arrives_at:  # he finishes the step first
            self._attack(random.choice([a for a in attacks if a != self.last_attack] or attacks), foe, now)

    def _possible_attacks(self, foe: Unit, away: float, end: Tile | None) -> list[str]:
        attacks = []
        if away <= SLAMS_FROM:
            attacks.append("slam")
        if in_reach(self.unit.stats, self.unit.position, foe.position):
            attacks.append("bite")
        if end and away <= LEAPS_FROM:
            attacks.append("leap")
        return attacks

    def _attack(self, name: str, foe: Unit, now: float) -> None:
        self.last_attack = name
        self.charges_made = 0
        match name:
            case "slam":
                self.world.slam(self.unit, now)
                self.busy_until = now + SLAM_DELAY + AFTER_SLAM
            case "bite":
                self.world.attack(self.unit, foe.id, now)
                self.busy_until = now + self.unit.stats.attack_pause + AFTER_BITE
            case "leap":
                if self.unit.hp <= self.unit.stats.max_hp * ANGRY_BELOW:
                    self.charging = replace(self.charging, in_a_row=ANGRY_LEAPS)
                self.aims_at = foe.id
                self.busy_until = now + GROWL_TIME
                self.world.scrape(self.unit, foe)

    # --- Peace ---

    def _rest(self, now: float) -> None:
        self.aims_at = None
        self.charges_made = 0
        self.has_looked = False
        self.charging = CHARGING["lycaon"]
        if self.most_foes > 1:
            self.most_foes = 1
            self.world.strengthen(self.unit, 0)
        if distance(self.unit.position, self.unit.home) > STROLL_DISTANCE:
            self.step_toward(self.unit.home, now, "trot")


class Lair:
    """Decides when Lycaon comes and when he leaves."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.lycaon: Lycaon | None = None  # also while he lies beaten
        self.comes_at: float | None = None  # None while nobody is near the den, or the wolves are still there
        self.leaves_at: float | None = None  # not None since he was beaten

    @property
    def is_empty(self) -> bool:
        return self.lycaon is None

    def think(self, now: float, are_wolves_beaten: bool) -> list[Unit]:
        """Returns the players whose task has changed."""
        if not self.lycaon:
            return self._wait(now, are_wolves_beaten)
        unit = self.lycaon.unit
        if unit.is_alive:
            self.lycaon.think(now)
            if not unit.came_for and not self._is_needed():
                self._leave()
        elif self.leaves_at is None:
            self.leaves_at = now + BODY_TIME
            winners = self.world.reward(unit, LYCAON_XP)
            for winner in winners:
                winner.quest = winner.quest.after_beating_lycaon()
            return winners
        elif now >= self.leaves_at:
            self._leave()
        return []

    def _wait(self, now: float, are_wolves_beaten: bool) -> list[Unit]:
        waiting = [
            player for player in self._players()
            if player.quest.awaits_lycaon and player.is_alive and distance(player.position, WOLF_DEN) <= GUARDS
        ]
        if not waiting or not are_wolves_beaten:
            self.comes_at = None
        elif self.comes_at is None:
            self.comes_at = now + COMES_AFTER
        elif now >= self.comes_at:
            self.comes_at = None
            hidden = [tile for tile in COMES_FROM if self._nearest_player(tile) >= OUT_OF_SIGHT]
            edge = hidden[0] if hidden else max(COMES_FROM, key=self._nearest_player)
            unit = self.world.add(Unit("lycaon", home=WOLF_DEN, respawn_time=inf, appears_at=edge))
            self.lycaon = Lycaon(self.world, unit)
            self.lycaon.busy_until = now + HOWL_TIME
            self.world.call(unit)
            for player in waiting:
                player.quest = player.quest.after_meeting_lycaon()
            return waiting
        return []

    def _is_needed(self) -> bool:
        """He waits for those who still have to beat him, unless others came for the wolves."""
        awaiting = [player for player in self._players() if player.quest.awaits_lycaon]
        if any(player.quest.wolf_hunt == "hunting" for player in self._players()):
            return any(distance(player.position, WOLF_DEN) <= GUARDS for player in awaiting)
        return bool(awaiting)

    def _leave(self) -> None:
        """Never before somebody's eyes."""
        if self._nearest_player(self.lycaon.unit.position) >= OUT_OF_SIGHT:
            self.world.remove(self.lycaon.unit.id)
            self.lycaon = self.leaves_at = None

    def _players(self) -> list[Unit]:
        return [unit for unit in self.world.units.values() if unit.kind == "player"]

    def _nearest_player(self, tile: Tile) -> float:
        """How far they are from this tile."""
        return min((distance(tile, player.position) for player in self._players()), default=inf)

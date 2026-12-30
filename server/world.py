"""The rules of the game: moving, fighting, dying and coming back. Knows nothing about the network."""
import random
import uuid
from dataclasses import dataclass, field, replace
from math import hypot

from pydantic import BaseModel

from server.messages import (
    ArmedEvent, AttackEvent, BlowEvent, CalmEvent, CallEvent, ChargeEvent, DazeEvent, GoreEvent, HeaveEvent, HpEvent, HuntEvent,
    HurryEvent, GatherEvent, LeapEvent, LeaveEvent, LevelEvent, LiftEvent, MoveEvent, PickEvent, PushEvent, RakeEvent, RoarEvent, ScrapeEvent, SkillEvent, SlamEvent,
    SpawnEvent, StingEvent, StrengthEvent, TossEvent, UnitInfo, WaxEvent,
)
from shared.bull_leap import Run, body_of_bull
from shared.flock import body_of
from shared.forest import FEATHERS, POST_TILE
from shared.homecoming import room_of_giant
from shared.levels import FEATHER_XP, LEAP_XP, PILE_XP, VEGETABLE_XP, WAX_XP, level_of, xp_for_fight
from shared.places import ISLAND, Door, Place, other_side
from shared.profile import Profile
from shared.quests import (
    WAX_SETS_IN, FOOD_HEALING, HEAVE_TIME, LIFT_TIME, PICK_TIME, STROKE_TIME, Quest, blow_time, can_reach_pile, can_reach_shell,
    can_reach_stone, can_reach_wax, can_take_pitchfork, can_talk, gather_time, picking_place, wax_time, weapon_of, who_listens,
)
from shared.skills import WAVE_SLOT, Skill, Way, skill_of
from shared.units import (
    KNOCK_TIME, PEACEFUL, PUSHED, RAGE_PAUSE, ROAR_TIME, SLAM_DAMAGE, SLAM_DELAY, SLAM_REACH, SOLID, Gait, Kind, Stats, Weapon, distance, in_reach,
    is_enraged, stats_of,
)
from shared.world import DIRECTION_VECTORS, Direction, Tile, in_bounds, neighbor

PLAYER_RESPAWN = 3.0  # seconds
SPAWN_SPACING = 2  # tiles between players who appear at the same time
SPAWN_ROWS = 4
FAR_ENOUGH = 4  # tiles, to find a free one
REST_BEFORE_HEALING = 5.0  # seconds without being hit
HEAL_PAUSE = 1.0
CLOCK_TOLERANCE = 0.1  # seconds an attack may arrive early because of the network


@dataclass
class Strike:
    """An attack that has started but not hit yet."""

    lands_at: float
    target_id: str | None  # None: the ground, which hurts everyone near


@dataclass
class SkillHit:
    """One hit of a strong blow that has not landed yet."""

    lands_at: float
    slot: int
    skill: Skill
    way: Way


@dataclass
class Unit:
    kind: Kind
    home: Tile
    respawn_time: float
    profile: Profile | None = None  # only players have one
    quest: Quest = Quest()  # only matters for players
    xp: int = 0  # the same
    appears_at: Tile | None = None  # if it is not home
    looks: Direction = "down"  # when it appears
    comes_through: Door | None = None  # the player has just come into this place on foot
    extra_hp: int = 0
    is_calm: bool = False  # does not fight now, so nobody can hurt it
    is_running: bool = False  # the bull: people do not have to walk around it, they have to leap
    lowest_hp: int = 0  # 1 = it can be beaten, but it does not die
    stats: Stats = field(init=False)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    position: Tile = (0, 0)
    direction: Direction = "down"
    hp: int = 0
    strike: Strike | None = None
    skill_hits: list[SkillHit] = field(default_factory=list)
    skills_ready_at: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    knocked_until: float = 0.0  # the wave has thrown it back, and it does nothing
    next_attack_at: float = 0.0
    next_heal_at: float = 0.0
    respawn_at: float = 0.0
    hit_by: set[str] = field(default_factory=set)  # who fights with this unit now
    lost_to: dict[str, int] = field(default_factory=dict)  # HP that each one took away since it was healthy
    came_for: set[str] = field(default_factory=set)  # the players for whom a cyclops came, or whom a pack hunts

    def __post_init__(self) -> None:
        self.learn_strength()

    def learn_strength(self) -> None:
        stats = stats_of(self.kind, self.profile, self.level, self.weapon)
        self.stats = replace(stats, max_hp=stats.max_hp + self.extra_hp)

    @property
    def level(self) -> int:
        return level_of(self.xp)

    @property
    def body(self) -> frozenset[Tile]:
        """The tiles that it takes."""
        if self.kind == "polyphemus":
            return room_of_giant(self.position)
        if self.kind == "minotaur":
            return frozenset() if self.is_running else frozenset({self.position})
        if self.kind == "bull":
            return frozenset() if self.is_running else body_of_bull(self.position)
        return body_of(self.position, self.direction) if self.kind == "sheep" else frozenset({self.position})

    @property
    def is_peaceful(self) -> bool:
        return self.is_calm or self.kind in PEACEFUL

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def weapon(self) -> Weapon | None:
        """Of a player; everyone else always has the same one."""
        return weapon_of(self.quest, self.profile) if self.kind == "player" and self.profile else None

    @property
    def is_armed(self) -> bool:
        return self.kind != "player" or self.quest.has_pitchfork

    @property
    def is_enraged(self) -> bool:
        return is_enraged(self.kind, self.hp, self.stats.max_hp)

    @property
    def attack_pause(self) -> float:
        return self.stats.attack_pause * (RAGE_PAUSE if self.is_enraged else 1)

    def reset(self) -> None:
        self.position = self.appears_at or self.home
        self.direction = self.looks
        self.hp = self.stats.max_hp
        self.strike = None
        self.skill_hits = []
        self.knocked_until = 0.0

    def keep_hands_busy(self, now: float, seconds: float) -> None:
        # Count from the allowed time: arriving early again and again must not make anyone faster.
        self.next_attack_at = max(now, self.next_attack_at) + seconds

    def info(self) -> UnitInfo:
        return UnitInfo(
            kind=self.kind, position=self.position, direction=self.direction, hp=self.hp,
            max_hp=self.stats.max_hp, profile=self.profile, weapon=self.weapon,
            level=self.level, came_for=self.came_for,
        )


class World:
    """Holds every unit of one place. What happens is added to `events`; the network code sends them out."""

    def __init__(self, place: Place = ISLAND) -> None:
        self.place = place
        self.units: dict[str, Unit] = {}
        self.events: list[BaseModel] = []
        self.progressed: list[Unit] = []  # players whose task has just changed by itself, or by a hit on the post; server/game.py saves it
        self.wax_sets_at: dict[str, float] = {}  # id of a player: when the wings of their Icarus are ready
        self.wax_thieves: list[Unit] = []  # players who have just taken wax; server/bees.py chases them
        self.chased_by_bees: set[str] = set()  # ids of players
        self.closed: frozenset[Tile] = frozenset()  # where players cannot walk for some time, see server/homecoming.py
        self.is_door_shut = False

    def take_events(self) -> list[BaseModel]:
        events, self.events = self.events, []
        return events

    # --- Coming and going ---

    def add(self, unit: Unit) -> Unit:
        self.units[unit.id] = unit
        self._appear(unit)
        return unit

    def add_player(
        self, profile: Profile, unit_id: str | None = None, quest: Quest = Quest(), xp: int = 0,
        door: Door | None = None,
    ) -> Unit:
        """door: the one through which the player comes in; None = they appear where everybody does."""
        unit = Unit(
            "player", home=self.place.spawn, respawn_time=PLAYER_RESPAWN, profile=profile, quest=quest, xp=xp
        )
        if unit_id:
            unit.id = unit_id
        unit.comes_through = door
        return self.add(unit)

    def remove(self, unit_id: str) -> None:
        self.wax_sets_at.pop(unit_id, None)
        if self.units.pop(unit_id, None):
            self.events.append(LeaveEvent(id=unit_id))

    # --- Actions ---

    def move(self, unit: Unit, direction: Direction, gait: Gait = "walk") -> bool:
        target = neighbor(unit.position, direction, self._blocked_for(unit))
        if not unit.is_alive or not target:
            return False
        unit.position = target
        unit.direction = direction
        self.events.append(MoveEvent(id=unit.id, position=target, direction=direction, gait=gait))
        return True

    def _blocked_for(self, unit: Unit) -> frozenset[Tile]:
        """Players cannot walk through sheep and a giant. Those look themselves where they go, see server/flock.py."""
        if unit.kind != "player":
            return self.place.blocked
        bodies = [other.body for other in self.units.values() if other.kind in SOLID]
        # The bull may stop where somebody stands, and then they can go away.
        return self.place.blocked.union(self.closed, *(body for body in bodies if unit.position not in body))

    def close(self, tiles: frozenset[Tile], is_door_shut: bool) -> None:
        """From now on players cannot walk there. Those who are there step aside."""
        self.closed, self.is_door_shut = tiles, is_door_shut
        for unit in self.units.values():
            if unit.kind == "player" and unit.position in tiles:
                unit.position = self._free_tile_near(unit.position, unit)
                self.events.append(MoveEvent(id=unit.id, position=unit.position, direction=unit.direction))

    def wade(self, unit: Unit, direction: Direction, gait: Gait = "walk") -> None:
        """A step outside the map, where only monsters go: in the sea, or in the opening of the cave."""
        x, y = unit.position
        dx, dy = DIRECTION_VECTORS[direction]
        unit.position = (x + dx, y + dy)
        unit.direction = direction
        self.events.append(MoveEvent(id=unit.id, position=unit.position, direction=direction, gait=gait))

    def attack(self, unit: Unit, target_id: str, now: float) -> bool:
        target = self.units.get(target_id)
        if (
            not unit.is_alive
            or not unit.is_armed
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or not target
            or not target.is_alive
            or target.kind == unit.kind  # players cannot hurt each other yet
            or target.is_peaceful
            or not in_reach(unit.stats, unit.position, target.position)
        ):
            return False
        unit.keep_hands_busy(now, unit.attack_pause)
        unit.strike = Strike(now + unit.stats.strike_delay, target_id)
        self.events.append(AttackEvent(id=unit.id, target_id=target_id))
        return True

    def use_skill(self, unit: Unit, slot: int, way: Way, now: float) -> bool:
        """A strong blow. It does not need a target: it hurts every enemy who is in its area when it lands."""
        skill = skill_of(unit.weapon, slot)
        if (
            not unit.is_alive
            or not skill
            or not (unit.quest.knows_wave if slot == WAVE_SLOT else unit.quest.knows_skills)
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or now < unit.skills_ready_at[slot] - CLOCK_TOLERANCE
        ):
            return False
        unit.keep_hands_busy(now, skill.time)
        unit.skills_ready_at[slot] = max(now, unit.skills_ready_at[slot]) + skill.pause
        unit.skill_hits = [SkillHit(now + seconds, slot, skill, way) for seconds in skill.hits_at]
        self.events.append(SkillEvent(id=unit.id, slot=slot, way=way))
        return True

    def swing(self, unit: Unit, slot: int, skill: Skill, way: Way, now: float) -> None:
        """The same for Polyphemus. server/polyphemus.py decides when."""
        unit.skill_hits = [SkillHit(now + seconds, slot, skill, way) for seconds in skill.hits_at]
        self.events.append(SkillEvent(id=unit.id, slot=slot, way=way))

    def throw(self, unit: Unit, slot: int, way: Way) -> None:
        """He bends down for a rock. way: where it lies. Later server/polyphemus.py tells where it falls."""
        self.events.append(SkillEvent(id=unit.id, slot=slot, way=way))

    def land_rock(self, unit: Unit, skill: Skill, place: Way, now: float) -> None:
        for target in list(self.units.values()):
            if target.kind == "player" and target.is_alive and distance(target.position, place) <= skill.reach:
                self._wound(target, unit, round(random.randint(*unit.stats.damage) * skill.strength), now)

    def slam(self, unit: Unit, now: float) -> None:
        """Strike the ground. Whoever is still near when the blow lands gets hurt."""
        unit.keep_hands_busy(now, SLAM_DELAY + unit.attack_pause)
        unit.strike = Strike(now + SLAM_DELAY, None)
        self.events.append(SlamEvent(id=unit.id))

    def roar(self, unit: Unit, now: float) -> None:
        unit.keep_hands_busy(now, ROAR_TIME)
        self.events.append(RoarEvent(id=unit.id))

    # What boars and wolves do; server/boar.py and server/pack.py decide when.

    def scrape(self, unit: Unit, target: Unit) -> None:
        self.events.append(ScrapeEvent(id=unit.id, target_id=target.id))

    def charge(self, unit: Unit, end: Tile) -> None:
        self.events.append(ChargeEvent(id=unit.id, end=end))

    def gore(self, unit: Unit, target: Unit, now: float) -> None:
        self.events.append(GoreEvent(id=unit.id, target_id=target.id, position=unit.position))
        self._wound(target, unit, random.randint(*unit.stats.damage), now)

    def daze(self, unit: Unit) -> None:
        self.events.append(DazeEvent(id=unit.id, position=unit.position))

    def call(self, unit: Unit) -> None:
        self.events.append(CallEvent(id=unit.id))

    def strengthen(self, unit: Unit, extra_hp: int) -> None:
        """The same part of its HP is left as before."""
        part = unit.hp / unit.stats.max_hp
        unit.extra_hp = extra_hp
        unit.learn_strength()
        unit.hp = max(1, round(unit.stats.max_hp * part))
        self.events.append(StrengthEvent(id=unit.id, hp=unit.hp, max_hp=unit.stats.max_hp))

    # What the bull in the yard does; server/bull.py decides when.

    def hurry(self, unit: Unit) -> None:
        self.events.append(HurryEvent(id=unit.id))

    def leap(self, unit: Unit, run: Run, meets_in: float) -> None:
        """Over the bull."""
        way, over, end = (-run.way[0], -run.way[1]), run.meeting_place(unit.position), run.lands_at(unit.position)
        unit.position = end
        self.events.append(LeapEvent(id=unit.id, way=way, over=over, end=end, meets_in=meets_in))

    def count_leap(self, unit: Unit) -> bool:
        """They have landed. Returns True if this changed their task."""
        quest = unit.quest.after_leap()
        if quest == unit.quest:
            return False
        unit.quest = quest
        self.give_xp(unit, LEAP_XP)
        return True

    def toss(self, unit: Unit, bull: Unit, way: Way, position: Tile, now: float, is_deadly: bool = False) -> None:
        """It hurts, but nobody dies of it, if it is not deadly."""
        unit.position = position
        self.events.append(TossEvent(id=unit.id, way=way, position=position))
        self._hurt(unit, min(random.randint(*bull.stats.damage), unit.hp - (not is_deadly)), now)

    def hurt(self, unit: Unit, damage: int, now: float) -> None:
        """By a falling stone, and nobody's fault."""
        self._hurt(unit, damage, now)

    def foes_of(self, enemy: Unit) -> list[Unit]:
        """Those he came for, and those who have hit him. Others can work in peace."""
        return [
            unit for unit in self.units.values()
            if unit.kind == "player" and unit.is_alive
            and (unit.id in enemy.came_for or unit.id in enemy.hit_by)
        ]

    def is_hunted(self, player: Unit) -> bool:
        """Has a living cyclops come for this player?"""
        return any(unit.is_alive and player.id in unit.came_for for unit in self.units.values())

    def hunt(self, enemy: Unit, players: set[str]) -> None:
        """Now these players are the ones he comes for."""
        enemy.came_for = set(players)
        self.events.append(HuntEvent(id=enemy.id, came_for=enemy.came_for))

    def talk(self, unit: Unit) -> bool:
        """Returns True if this changed the player's task or gave food."""
        speaker = who_listens(unit.position, unit.quest)
        if not unit.is_alive or not speaker:
            return False
        quest = unit.quest.after_talk(self.is_hunted(unit), speaker)
        if quest == unit.quest:
            return False
        unit.quest = quest
        return True

    def pick(self, unit: Unit, vegetable: int, now: float) -> bool:
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or not unit.quest.can_pick(vegetable)
            or unit.position != picking_place(vegetable)
        ):
            return False
        unit.keep_hands_busy(now, PICK_TIME)
        unit.quest = unit.quest.after_picking(vegetable)
        self.events.append(PickEvent(id=unit.id, vegetable=vegetable))
        self.give_xp(unit, VEGETABLE_XP)
        return True

    def gather(self, unit: Unit, feather: int, now: float) -> bool:
        """Take one of the feathers by the stream."""
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or unit.quest.place != "forest"
            or not unit.quest.can_gather(feather)
            or unit.position != FEATHERS[feather]
        ):
            return False
        unit.keep_hands_busy(now, gather_time(unit.weapon))
        unit.quest = unit.quest.after_gathering(feather)
        self.events.append(GatherEvent(id=unit.id, feather=feather))
        self.give_xp(unit, FEATHER_XP)
        return True

    def take_wax(self, unit: Unit, now: float) -> bool:
        """The bees do not like it."""
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or unit.quest.place != "forest"
            or not unit.quest.seeks_wax
            or not can_reach_wax(unit.position)
        ):
            return False
        unit.keep_hands_busy(now, wax_time(unit.weapon))
        unit.quest = unit.quest.after_taking_wax()
        self.wax_thieves.append(unit)
        self.events.append(WaxEvent(id=unit.id))
        self.give_xp(unit, WAX_XP)
        return True

    def sting(self, unit: Unit, damage: int, now: float) -> None:
        self.events.append(StingEvent(id=unit.id))
        self._hurt(unit, damage, now)

    def calm_bees(self, unit: Unit) -> None:
        self.events.append(CalmEvent(id=unit.id))

    def eat(self, unit: Unit) -> bool:
        """Food is not wasted on someone who is healthy."""
        if not unit.is_alive or not unit.quest.has_food or unit.hp == unit.stats.max_hp:
            return False
        unit.quest = unit.quest.after_eating()
        self.set_hp(unit, unit.hp + FOOD_HEALING)
        return True

    def take_pitchfork(self, unit: Unit) -> bool:
        quest = unit.quest.after_taking_pitchfork()
        if not unit.is_alive or not can_take_pitchfork(unit.position) or quest == unit.quest:
            return False
        unit.quest = quest
        self.events.append(ArmedEvent(id=unit.id))
        return True

    def blow(self, unit: Unit, now: float) -> bool:
        """Call a cyclops with the seashell. server/invasion.py brings him."""
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or not unit.quest.can_call_cyclops
            or not can_reach_shell(unit.position)
        ):
            return False
        unit.keep_hands_busy(now, blow_time(unit.weapon))
        self.events.append(BlowEvent(id=unit.id))
        return True

    def heave(self, unit: Unit, now: float) -> bool:
        """Try to lift the stone. Whoever is strong enough gets the gift."""
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or not unit.quest.can_heave
            or not can_reach_stone(unit.position)
        ):
            return False
        if unit.quest.can_lift(unit.level):
            unit.keep_hands_busy(now, LIFT_TIME)
            unit.quest = unit.quest.after_lifting()
            unit.learn_strength()
            self.events.append(LiftEvent(id=unit.id))
        else:
            unit.keep_hands_busy(now, HEAVE_TIME)
            unit.quest = unit.quest.after_heaving()
            self.events.append(HeaveEvent(id=unit.id))
        return True

    def drift(self, unit: Unit) -> bool:
        """The wave of the last night carries the player away, to another place."""
        return self._change_place(unit, unit.quest.after_the_wave())

    def sail(self, unit: Unit) -> bool:
        """Take the boat over the sea."""
        if not unit.is_alive or not self.place.is_by_boat(unit.position):
            return False
        return self._change_place(unit, unit.quest.after_sailing(other_side(self.place.name, unit.quest.has_departed)))

    def depart(self, unit: Unit) -> bool:
        """Sail to Crete with Icarus."""
        if not unit.is_alive or not self.place.is_by_boat(unit.position):
            return False
        return self._change_place(unit, unit.quest.after_departure())

    def lead_out(self, unit: Unit) -> bool:
        """Out of the labyrinth, with everybody who has waited there. The way back is not played."""
        if not unit.is_alive or not can_talk(unit.position, "theseus", unit.quest):
            return False
        return self._change_place(unit, unit.quest.after_leading_out())

    def go_home(self, unit: Unit) -> bool:
        """Sail away from Crete when everything is done there."""
        if not unit.is_alive or not self.place.is_by_boat(unit.position):
            return False
        return self._change_place(unit, unit.quest.after_going_home())

    def pass_door(self, unit: Unit) -> bool:
        """Go into the cave or the palace, or out of it."""
        if not unit.is_alive or self.is_door_shut or not (door := self.place.door_by(unit.position)):
            return False
        return self._change_place(unit, unit.quest.after_door(door.leads_to))

    def dive(self, unit: Unit) -> bool:
        """Down to the bottom of the sea, or up from it."""
        if not unit.is_alive or not self.place.is_by_dive(unit.position):
            return False
        return self._change_place(unit, unit.quest.after_diving(self.place.dive.leads_to))

    def _change_place(self, unit: Unit, quest: Quest) -> bool:
        """Leave this one. server/game.py then adds the player to the world of the new place."""
        if quest == unit.quest:
            return False
        unit.quest = quest
        self.remove(unit.id)
        return True

    def rake(self, unit: Unit, pile: int, now: float) -> bool:
        if (
            not unit.is_alive
            or now < unit.next_attack_at - CLOCK_TOLERANCE  # the same hands fight and rake
            or not unit.quest.can_rake(pile)
            or not can_reach_pile(unit.position, pile)
        ):
            return False
        unit.keep_hands_busy(now, STROKE_TIME)
        unit.quest = unit.quest.after_stroke(pile)
        self.events.append(RakeEvent(id=unit.id, pile=pile))
        if unit.quest.is_gathered(pile):
            self.give_xp(unit, PILE_XP)
        return True

    def reward(self, fallen: Unit, xp: int) -> list[Unit]:
        """Everyone who has wounded the fallen enemy gets experience. Returns them."""
        winners = [unit for unit in self.units.values() if unit.id in fallen.lost_to]
        for unit in winners:
            self.give_xp(unit, xp_for_fight(fallen.lost_to[unit.id], fallen.stats.max_hp, xp))
        return winners

    def give_xp(self, unit: Unit, xp: int) -> None:
        """A new level makes the player stronger at once, and heals all wounds."""
        before = unit.level
        unit.xp += xp
        if unit.level == before:
            return
        unit.learn_strength()
        if unit.is_alive:
            unit.hp = unit.stats.max_hp
        self.events.append(LevelEvent(id=unit.id, level=unit.level, hp=unit.hp))

    # --- Time ---

    def tick(self, now: float) -> None:
        """Do everything that was due by now."""
        for unit in list(self.units.values()):
            if unit.quest and unit.quest.awaits_wings:
                self._let_wax_set(unit, now)
            if not unit.is_alive:
                if now >= unit.respawn_at:
                    self._appear(unit)
                continue
            if unit.strike and now >= unit.strike.lands_at:
                self._land_strike(unit, now)
            while unit.skill_hits and now >= unit.skill_hits[0].lands_at:
                self._land_skill(unit, unit.skill_hits.pop(0), now)
            if unit.hp < unit.stats.max_hp and now >= unit.next_heal_at:
                unit.next_heal_at = now + HEAL_PAUSE
                self.set_hp(unit, unit.hp + unit.stats.healing)

    def _let_wax_set(self, unit: Unit, now: float) -> None:
        if now >= self.wax_sets_at.setdefault(unit.id, now + WAX_SETS_IN):
            del self.wax_sets_at[unit.id]
            unit.quest = unit.quest.after_wax_has_set()
            self.progressed.append(unit)

    def set_hp(self, unit: Unit, hp: int) -> None:
        unit.hp = max(unit.lowest_hp, min(hp, unit.stats.max_hp))
        if unit.hp == unit.stats.max_hp:
            unit.lost_to.clear()
        self.events.append(HpEvent(id=unit.id, hp=unit.hp))

    def _land_strike(self, unit: Unit, now: float) -> None:
        """Stepping away in time avoids the hit."""
        target_id, unit.strike = unit.strike.target_id, None
        if target_id is None:
            for target in self.foes_of(unit):
                if distance(unit.position, target.position) <= SLAM_REACH:
                    self._wound(target, unit, random.randint(*SLAM_DAMAGE), now)
            return
        target = self.units.get(target_id)
        if target and target.is_alive and in_reach(unit.stats, unit.position, target.position):
            self._wound(target, unit, random.randint(*unit.stats.damage), now)

    def _land_skill(self, unit: Unit, hit: SkillHit, now: float) -> None:
        for target in list(self.units.values()):
            if target.kind == unit.kind or target.is_peaceful or not target.is_alive:  # players cannot hurt each other
                continue
            if hit.skill.can_hit(unit.position, hit.way, target.position):
                self._wound(target, unit, round(random.randint(*unit.stats.damage) * hit.skill.strength), now)
                if hit.skill.push:
                    self._push(target, unit.position, hit.way, hit.skill.push, now)
        # Only the last hit counts, so that one skill is one drill.
        if hit.slot != WAVE_SLOT and not unit.skill_hits and self.place.name == "forest" and hit.skill.can_hit(unit.position, hit.way, POST_TILE):
            quest = unit.quest.after_drill(hit.slot)
            if quest != unit.quest:
                unit.quest = quest
                self.progressed.append(unit)

    def _push(self, target: Unit, away_from: Tile, way: Way, push: float, now: float) -> None:
        """Throw an enemy back, as far as nothing is in the way. way: where, if it stands on the same tile."""
        length = push * PUSHED.get(target.kind, 0)
        if not length or not target.is_alive or not self.place.is_free(target.position):  # nobody pushes a cyclops in the sea
            return
        dx, dy = target.position[0] - away_from[0], target.position[1] - away_from[1]
        dx, dy = (dx, dy) if dx or dy else way
        whole = hypot(dx, dy)
        taken = {tile for unit in self.units.values() if unit is not target and unit.is_alive for tile in unit.body}
        x, y = target.position
        for step in range(1, round(length * 4) + 1):
            tile = round(x + dx / whole * step / 4), round(y + dy / whole * step / 4)
            if not self.place.is_free(tile):
                break
            if tile not in taken:
                target.position = tile
        target.strike, target.skill_hits = None, []
        target.knocked_until = now + KNOCK_TIME
        self.events.append(PushEvent(id=target.id, position=target.position))

    def _wound(self, target: Unit, unit: Unit, damage: int, now: float) -> None:
        damage = min(damage, target.hp)
        target.hit_by.add(unit.id)
        target.lost_to[unit.id] = target.lost_to.get(unit.id, 0) + damage
        self._hurt(target, damage, now)

    def _hurt(self, target: Unit, damage: int, now: float) -> None:
        target.next_heal_at = now + REST_BEFORE_HEALING
        self.set_hp(target, target.hp - damage)
        if not target.is_alive:
            target.strike = None
            target.skill_hits = []
            target.respawn_at = now + target.respawn_time

    def _appear(self, unit: Unit) -> None:
        if unit.kind == "player":
            unit.home = self._free_spawn_tile(unit)
        unit.reset()
        if unit.comes_through:
            unit.position, unit.direction = self._free_tile_near(unit.comes_through.tile, unit), unit.comes_through.way_in
            unit.comes_through = None  # after a defeat they appear where everybody does
        self.events.append(SpawnEvent(id=unit.id, **unit.info().model_dump()))

    def _free_tile_near(self, middle: Tile, newcomer: Unit) -> Tile:
        """This one, or the closest where nobody stands."""
        taken = {tile for unit in self.units.values() if unit is not newcomer for tile in unit.body}
        x, y = middle
        near = [(x + dx, y + dy) for dx in range(-FAR_ENOUGH, FAR_ENOUGH + 1) for dy in range(-FAR_ENOUGH, FAR_ENOUGH + 1)]
        free = [tile for tile in near if self.place.is_free(tile) and tile not in taken | self.closed]
        return min(free, key=lambda tile: distance(tile, middle), default=middle)

    def _free_spawn_tile(self, newcomer: Unit) -> Tile:
        """The closest place to the spawn where nobody stands yet."""
        taken = {tile for unit in self.units.values() if unit is not newcomer for tile in unit.body}
        spawn = self.place.camp if self.place.camp and newcomer.quest.has_met_theseus else self.place.spawn
        x, y = spawn
        tiles = [
            (x + column * SPAWN_SPACING, y + row * SPAWN_SPACING)
            for row in range(SPAWN_ROWS) for column in range(SPAWN_ROWS)
        ]
        free = [tile for tile in tiles if in_bounds(tile) and tile not in taken | self.place.blocked]
        return min(free, key=lambda tile: distance(tile, spawn), default=spawn)

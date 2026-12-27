"""The rules of the game: moving, fighting, dying and coming back. Knows nothing about the network."""
import random
import uuid
from dataclasses import dataclass, field, replace

from pydantic import BaseModel

from server.messages import (
    ArmedEvent, AttackEvent, HpEvent, LeaveEvent, MoveEvent, PickEvent, RakeEvent, RoarEvent, SlamEvent,
    SpawnEvent, UnitInfo,
)
from shared.profile import Profile
from shared.quests import (
    FOOD_HEALING, PICK_TIME, STROKE_TIME, Quest, can_reach_pile, can_take_pitchfork, can_talk,
    picking_place,
)
from shared.units import (
    RAGE_PAUSE, ROAR_TIME, SLAM_DAMAGE, SLAM_DELAY, SLAM_REACH, Kind, Stats, distance, in_reach,
    is_enraged, stats_of,
)
from shared.world import DIRECTION_VECTORS, SPAWN_TILE, Direction, Tile, neighbor

PLAYER_RESPAWN = 3.0  # seconds
SPAWN_SPACING = 2  # tiles between players who appear at the same time
SPAWN_ROWS = 4
REST_BEFORE_HEALING = 5.0  # seconds without being hit
HEAL_PAUSE = 1.0
CLOCK_TOLERANCE = 0.1  # seconds an attack may arrive early because of the network


@dataclass
class Strike:
    """An attack that has started but not hit yet."""

    lands_at: float
    target_id: str | None  # None: the ground, which hurts everyone near


@dataclass
class Unit:
    kind: Kind
    home: Tile
    respawn_time: float
    profile: Profile | None = None  # only players have one
    quest: Quest = Quest()  # only matters for players
    appears_at: Tile | None = None  # if it is not home
    extra_hp: int = 0
    stats: Stats = field(init=False)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    position: Tile = (0, 0)
    direction: Direction = "down"
    hp: int = 0
    strike: Strike | None = None
    next_attack_at: float = 0.0
    next_heal_at: float = 0.0
    respawn_at: float = 0.0
    hit_by: set[str] = field(default_factory=set)  # who has wounded this unit since it was healthy

    def __post_init__(self) -> None:
        stats = stats_of(self.kind, self.profile)
        self.stats = replace(stats, max_hp=stats.max_hp + self.extra_hp)

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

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
        self.direction = "down"
        self.hp = self.stats.max_hp
        self.strike = None

    def keep_hands_busy(self, now: float, seconds: float) -> None:
        # Count from the allowed time: arriving early again and again must not make anyone faster.
        self.next_attack_at = max(now, self.next_attack_at) + seconds

    def info(self) -> UnitInfo:
        return UnitInfo(
            kind=self.kind, position=self.position, direction=self.direction, hp=self.hp,
            max_hp=self.stats.max_hp, profile=self.profile, is_armed=self.is_armed,
        )


class World:
    """Holds every unit. What happens is added to `events`; the network code sends them out."""

    def __init__(self) -> None:
        self.units: dict[str, Unit] = {}
        self.events: list[BaseModel] = []

    def take_events(self) -> list[BaseModel]:
        events, self.events = self.events, []
        return events

    # --- Coming and going ---

    def add(self, unit: Unit) -> Unit:
        self.units[unit.id] = unit
        self._appear(unit)
        return unit

    def add_player(
        self, profile: Profile, unit_id: str | None = None, quest: Quest = Quest()
    ) -> Unit:
        unit = Unit(
            "player", home=SPAWN_TILE, respawn_time=PLAYER_RESPAWN, profile=profile, quest=quest
        )
        if unit_id:
            unit.id = unit_id
        return self.add(unit)

    def remove(self, unit_id: str) -> None:
        if self.units.pop(unit_id, None):
            self.events.append(LeaveEvent(id=unit_id))

    # --- Actions ---

    def move(self, unit: Unit, direction: Direction) -> bool:
        target = neighbor(unit.position, direction)
        if not unit.is_alive or not target:
            return False
        unit.position = target
        unit.direction = direction
        self.events.append(MoveEvent(id=unit.id, position=target, direction=direction))
        return True

    def wade(self, unit: Unit, direction: Direction) -> None:
        """A step in the sea, outside the map, where only monsters go."""
        x, y = unit.position
        dx, dy = DIRECTION_VECTORS[direction]
        unit.position = (x + dx, y + dy)
        unit.direction = direction
        self.events.append(MoveEvent(id=unit.id, position=unit.position, direction=direction))

    def attack(self, unit: Unit, target_id: str, now: float) -> bool:
        target = self.units.get(target_id)
        if (
            not unit.is_alive
            or not unit.is_armed
            or now < unit.next_attack_at - CLOCK_TOLERANCE
            or not target
            or not target.is_alive
            or target.kind == unit.kind  # players cannot hurt each other yet
            or not in_reach(unit.kind, unit.position, target.position)
        ):
            return False
        unit.keep_hands_busy(now, unit.attack_pause)
        unit.strike = Strike(now + unit.stats.strike_delay, target_id)
        self.events.append(AttackEvent(id=unit.id, target_id=target_id))
        return True

    def slam(self, unit: Unit, now: float) -> None:
        """Strike the ground. Whoever is still near when the blow lands gets hurt."""
        unit.keep_hands_busy(now, SLAM_DELAY + unit.attack_pause)
        unit.strike = Strike(now + SLAM_DELAY, None)
        self.events.append(SlamEvent(id=unit.id))

    def roar(self, unit: Unit, now: float) -> None:
        unit.keep_hands_busy(now, ROAR_TIME)
        self.events.append(RoarEvent(id=unit.id))

    def foes_of(self, enemy: Unit) -> list[Unit]:
        """Those he came for, and those who have hit him. Others can work in peace."""
        return [
            unit for unit in self.units.values()
            if unit.kind == "player" and unit.is_alive
            and (unit.quest.awaits_cyclops or unit.id in enemy.hit_by)
        ]

    @property
    def is_attacked(self) -> bool:
        return any(unit.kind != "player" and unit.is_alive for unit in self.units.values())

    def talk(self, unit: Unit) -> bool:
        """Returns True if this changed the player's task or gave food."""
        quest = unit.quest.after_talk(self.is_attacked)
        if not unit.is_alive or not can_talk(unit.position) or quest == unit.quest:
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
        return True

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
        return True

    # --- Time ---

    def tick(self, now: float) -> None:
        """Do everything that was due by now."""
        for unit in list(self.units.values()):
            if not unit.is_alive:
                if now >= unit.respawn_at:
                    self._appear(unit)
                continue
            if unit.strike and now >= unit.strike.lands_at:
                self._land_strike(unit, now)
            if unit.hp < unit.stats.max_hp and now >= unit.next_heal_at:
                unit.next_heal_at = now + HEAL_PAUSE
                self.set_hp(unit, unit.hp + unit.stats.healing)

    def set_hp(self, unit: Unit, hp: int) -> None:
        unit.hp = max(0, min(hp, unit.stats.max_hp))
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
        if target and target.is_alive and in_reach(unit.kind, unit.position, target.position):
            self._wound(target, unit, random.randint(*unit.stats.damage), now)

    def _wound(self, target: Unit, unit: Unit, damage: int, now: float) -> None:
        target.next_heal_at = now + REST_BEFORE_HEALING
        target.hit_by.add(unit.id)
        self.set_hp(target, target.hp - damage)
        if not target.is_alive:
            target.strike = None
            target.respawn_at = now + target.respawn_time

    def _appear(self, unit: Unit) -> None:
        if unit.kind == "player":
            unit.home = self._free_spawn_tile(unit)
        unit.reset()
        self.events.append(SpawnEvent(id=unit.id, **unit.info().model_dump()))

    def _free_spawn_tile(self, newcomer: Unit) -> Tile:
        """The closest place to the spawn where nobody stands yet."""
        taken = {unit.position for unit in self.units.values() if unit is not newcomer}
        x, y = SPAWN_TILE
        tiles = [
            (x + column * SPAWN_SPACING, y + row * SPAWN_SPACING)
            for row in range(SPAWN_ROWS) for column in range(SPAWN_ROWS)
        ]
        free = [tile for tile in tiles if tile not in taken]
        return min(free, key=lambda tile: distance(tile, SPAWN_TILE), default=SPAWN_TILE)

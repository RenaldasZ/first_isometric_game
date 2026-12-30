"""The wolves of Lycaon. They live in the depth of the forest, and a pack thinks together.

They surround a player and circle around, and only one of them attacks at a time: it growls, crouches and leaps
along a straight line. Whoever steps aside is safe, and that wolf is easy to hit for a moment. A wolf that is hit
while it growls loses its courage.

They attack only those whom Heracles has told about them. Everyone else may walk by, if they do not touch them.
When all of them are beaten, Lycaon himself comes, see server/lycaon.py.
"""
import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from math import atan2, cos, inf, pi, sin

from server.charger import STROLL_DISTANCE, Charger
from server.lycaon import Lair
from server.world import REST_BEFORE_HEALING, Unit, World
from shared.forest import BEE_TREE, WOLF_DEN
from shared.levels import WOLF_XP
from shared.units import distance, in_reach
from shared.world import Tile

HOMES: tuple[Tile, ...] = ((34, 33), (36, 34), (34, 36), (32, 34))  # around WOLF_DEN
SEES_AT = 6.5  # tiles from any of the wolves
GIVES_UP_AT = 13.0  # tiles from the den; the clearing of Heracles is almost as far
STROLL_PAUSE = (4.0, 11.0)  # seconds

RING = 3.0  # tiles from the player to the wolves around him
RING_TURNS = pi / 4  # how far they go around in one time
RING_PAUSE = (1.6, 3.0)  # seconds they stand and look before they go on
FAR_FROM_RING = 2.5  # tiles; from farther away a wolf runs and does not trot

FIRST_ATTACK = 2.2  # seconds after they have noticed somebody
ATTACK_PAUSE = (0.7, 1.6)  # seconds after one wolf has finished until the next one starts
GROWL_TIME = 0.55  # seconds until it chooses the line; then it crouches for a moment more, see CHARGING
LEAPS_FROM = (1.6, 5.0)  # tiles; whoever is nearer gets bitten at once
FLINCH_TIME = 0.6  # seconds

BODY_TIME = 12.0  # seconds a beaten one lies on the ground
RETURN_TIME = 60.0  # seconds after the last fight until others come in place of the beaten ones
NEAR_BEES = 3.5  # tiles from their tree; wolves are afraid of them, and leave whoever is there, or is chased by them
OUT_OF_SIGHT = 11.0  # tiles from every player


class Wolf(Charger):
    after_hit = 0.9
    charge_pause = (0.0, 0.2)

    def __init__(self, world: World, unit: Unit) -> None:
        super().__init__(world, unit)
        self.growls_at: Unit | None = None  # the player for whom it is ready to leap
        self.seen_hp = unit.hp
        self.next_stroll_at = 0.0

    def notice_wound(self, now: float) -> None:
        """It hurts: no leap this time."""
        was, self.seen_hp = self.seen_hp, self.unit.hp
        if self.unit.hp < was and self.growls_at:
            self.growls_at = None
            self.busy_until = now + FLINCH_TIME
        if self.notice_push(now):
            self.growls_at = None


@dataclass
class Ring:
    """The wolves around one player."""

    foe: Unit
    next_attack_at: float
    turned: float = 0.0  # radians
    turns_at: float = 0.0
    way_around: int = 1  # or -1
    wolves: list[Wolf] = field(default_factory=list)
    called: Wolf | None = None  # the next attacker, who still has to finish its step
    attacker: Wolf | None = None
    last_attacker: Wolf | None = None


class Pack:
    def __init__(self, world: World) -> None:
        self.world = world
        self.wolves: list[Wolf] = []  # the living ones
        self.rings: dict[str, Ring] = {}  # by the id of a player
        self.bodies: dict[str, float] = {}  # ids of beaten wolves, and when they disappear
        self.lair = Lair(world)
        self.comes_at = 0.0  # when those who are missing may come

    def think(self, now: float) -> list[Unit]:
        """Returns the players whose task has changed or who have just got their reward."""
        self._remove_bodies(now)
        self._come_and_go(now)
        winners = self._count_fallen(now)
        self._choose_foes(now)
        for ring in self.rings.values():
            self._attack_in_turn(ring, now)
        for wolf in self.wolves:
            if wolf.charge:
                wolf.run(now)
            elif not wolf.is_busy(now) and not self.rings:
                self._rest(wolf, now)
        for ring in self.rings.values():
            self._go_around(ring, now)
        return winners + self.lair.think(now, are_wolves_beaten=not self.wolves)

    # --- Whom to fight ---

    def _choose_foes(self, now: float) -> None:
        """If one wolf sees somebody, all of them know."""
        foes = [player for player in self._players() if self._is_foe(player)]
        if {foe.id for foe in foes} != set(self.rings):
            self.rings = {foe.id: self.rings.get(foe.id) or Ring(foe, now + FIRST_ATTACK) for foe in foes}
            for wolf in self.wolves:
                self.world.hunt(wolf.unit, set(self.rings))
                if not self.rings:
                    wolf.unit.hit_by.clear()
                    self.comes_at = now + RETURN_TIME
        for ring in self.rings.values():
            ring.wolves = [wolf for wolf in ring.wolves if wolf in self.wolves]
        sizes = [len(ring.wolves) for ring in self.rings.values()]
        if sizes and (sum(sizes) != len(self.wolves) or max(sizes) - min(sizes) > 1):
            self._share_foes()

    def _is_foe(self, player: Unit) -> bool:
        if not player.is_alive or distance(player.position, WOLF_DEN) > GIVES_UP_AT:
            return False
        if any(player.id in wolf.unit.hit_by for wolf in self.wolves):
            return True
        if player.id in self.world.chased_by_bees or distance(player.position, BEE_TREE) <= NEAR_BEES:
            return False
        if player.id in self.rings:
            return True
        return player.quest.meets_wolves and any(distance(wolf.unit.position, player.position) <= SEES_AT for wolf in self.wolves)

    def _share_foes(self) -> None:
        """Every player gets as many wolves as the others, the nearest ones first."""
        free = list(self.wolves)
        for ring in self.rings.values():
            ring.wolves = []
        while free:
            for ring in self.rings.values():
                if free:
                    nearest = min(free, key=lambda wolf: distance(wolf.unit.position, ring.foe.position))
                    free.remove(nearest)
                    ring.wolves.append(nearest)

    # --- The fight ---

    def _attack_in_turn(self, ring: Ring, now: float) -> None:
        attacker = ring.attacker
        for wolf in ring.wolves:
            wolf.notice_wound(now)
            wolf.unit.next_heal_at = now + REST_BEFORE_HEALING  # not before the fight ends
            if wolf is not attacker:
                wolf.growls_at = None
        if attacker:
            if attacker in ring.wolves and attacker.growls_at:
                if now >= attacker.busy_until:
                    self._leap(attacker, now)
                return
            if attacker in ring.wolves and (attacker.charge or attacker.unit.strike):
                return
            ring.attacker = None
            ring.next_attack_at = now + random.uniform(*ATTACK_PAUSE)
        if now >= ring.next_attack_at:
            self._choose_attacker(ring, now)

    def _choose_attacker(self, ring: Ring, now: float) -> None:
        foe = ring.foe
        ready = [wolf for wolf in ring.wolves if now >= wolf.busy_until and self._can_attack(wolf, foe)]
        if ring.called not in ready:
            others = [wolf for wolf in ready if wolf is not ring.last_attacker]
            ring.called = random.choice(others or ready) if ready else None
        wolf = ring.called
        if not wolf or now < wolf.arrives_at:
            return
        ring.called = None
        ring.attacker = ring.last_attacker = wolf
        if in_reach(wolf.unit.stats, wolf.unit.position, foe.position):
            self.world.attack(wolf.unit, foe.id, now)
            wolf.busy_until = now + wolf.unit.stats.attack_pause
        else:
            wolf.growls_at = foe
            wolf.busy_until = now + GROWL_TIME
            self.world.scrape(wolf.unit, foe)

    @staticmethod
    def _can_attack(wolf: Wolf, foe: Unit) -> bool:
        away = distance(wolf.unit.position, foe.position)
        if in_reach(wolf.unit.stats, wolf.unit.position, foe.position):
            return True
        return LEAPS_FROM[0] <= away <= LEAPS_FROM[1] and wolf.end_of_charge(foe.position) is not None

    @staticmethod
    def _leap(wolf: Wolf, now: float) -> None:
        foe, wolf.growls_at = wolf.growls_at, None
        end = wolf.end_of_charge(foe.position)
        if end and distance(wolf.unit.position, foe.position) <= LEAPS_FROM[1]:
            wolf.start_charge(end, now)

    def _go_around(self, ring: Ring, now: float) -> None:
        if now >= ring.turns_at:
            ring.turns_at = now + random.uniform(*RING_PAUSE)
            ring.turned += ring.way_around * RING_TURNS
            if random.random() < 0.25:
                ring.way_around *= -1
        x, y = ring.foe.position
        near_foe = frozenset((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
        for wolf, tile in self._places_around(ring):
            if wolf in (ring.called, ring.attacker) or wolf.charge or wolf.is_busy(now) or wolf.unit.position == tile:
                continue
            is_far = distance(wolf.unit.position, tile) > FAR_FROM_RING
            wolf.step_toward(tile, now, "run" if is_far else "trot", avoid=near_foe - {tile})

    def _places_around(self, ring: Ring) -> Iterable[tuple[Wolf, Tile]]:
        """The wolves keep their order around the player, so they never cross each other's way."""
        x, y = ring.foe.position

        def angle(wolf: Wolf) -> float:
            return atan2(wolf.unit.position[1] - y, wolf.unit.position[0] - x)

        wolves = sorted(ring.wolves, key=lambda wolf: (angle(wolf) - ring.turned) % (2 * pi))
        taken: set[Tile] = set()
        for i, wolf in enumerate(wolves):
            way = ring.turned + 2 * pi * (i + 0.5) / len(wolves)
            tile = self._free_tile((x + RING * cos(way), y + RING * sin(way)), taken)
            taken.add(tile)
            yield wolf, tile

    def _free_tile(self, place: tuple[float, float], taken: set[Tile]) -> Tile:
        x, y = round(place[0]), round(place[1])
        near = [(x + dx, y + dy) for dx in range(-3, 4) for dy in range(-3, 4)]
        free = [tile for tile in near if self.world.place.is_free(tile) and tile not in taken]
        return min(free, key=lambda tile: distance(tile, place), default=(x, y))

    # --- Peace ---

    def _rest(self, wolf: Wolf, now: float) -> None:
        wolf.growls_at = None
        if distance(wolf.unit.position, wolf.unit.home) > STROLL_DISTANCE:
            wolf.step_toward(wolf.unit.home, now, "trot")
        elif now >= wolf.next_stroll_at:
            wolf.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            wolf.stroll(now)

    def _come_and_go(self, now: float) -> None:
        """They are here while somebody in the forest can fight with them, and never appear before somebody's eyes."""
        if self.rings:
            return
        quests = [player.quest for player in self._players() if player.quest.meets_wolves]
        if not quests:
            for wolf in self.wolves:
                self.world.remove(wolf.unit.id)
            self.wolves = []
        elif not self.lair.is_empty or all(quest.awaits_lycaon for quest in quests):
            pass  # it is his time now
        elif now >= self.comes_at and len(self.wolves) < len(HOMES) and self._is_unseen(WOLF_DEN):
            taken = {wolf.unit.home for wolf in self.wolves}
            for home in HOMES:
                if home not in taken:
                    self.wolves.append(Wolf(self.world, self.world.add(Unit("wolf", home=home, respawn_time=inf))))

    def _count_fallen(self, now: float) -> list[Unit]:
        winners = []
        for wolf in list(self.wolves):
            if not wolf.unit.is_alive:
                self.wolves.remove(wolf)
                self.bodies[wolf.unit.id] = now + BODY_TIME
                self.comes_at = now + RETURN_TIME
                for unit in self.world.reward(wolf.unit, WOLF_XP):
                    unit.quest = unit.quest.after_beating_wolf()
                    if unit not in winners:
                        winners.append(unit)
        if not self.wolves:
            self.rings = {}
        return winners

    def _remove_bodies(self, now: float) -> None:
        for unit_id, time in list(self.bodies.items()):
            if now >= time:
                del self.bodies[unit_id]
                self.world.remove(unit_id)

    def _players(self) -> list[Unit]:
        return [unit for unit in self.world.units.values() if unit.kind == "player"]

    def _is_unseen(self, tile: Tile) -> bool:
        return all(distance(tile, player.position) >= OUT_OF_SIGHT for player in self._players())

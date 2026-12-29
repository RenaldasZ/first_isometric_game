"""How Polyphemus fights. He walks to the nearest player and strikes slowly and widely with his club.

He never hurts his sheep: he looks for a place from which a blow hits only the player. If there is no such place,
he waits a little and then sends the nearest sheep away.

Wounded, he does not come to the players any more. He goes to a pile of rocks far from them and throws a few,
and then to another pile. A pillar stops a rock, but breaks.

Badly wounded, he strikes the fire, and the smoke blinds him. From then on he only knows where he has heard a step,
or from where somebody has hit him. While his own club makes noise, he hears nothing.
"""
import random
from dataclasses import dataclass
from math import hypot

from server.messages import PillarEvent, RockEvent, SmokeEvent
from server.world import REST_BEFORE_HEALING, Unit, World
from shared.cave import CAVE_BLOCKED, EMBERS, ROCK_PILES
from shared.homecoming import FIREWOOD, room_of_giant
from shared.pathfinding import find_path
from shared.polyphemus import (
    AIMS_AFTER, BLIND_BELOW, DEAF_AFTER, GIANT_BLOWS, GIANT_HP_FOR_EACH_HELPER, POUND, ROCK, ROCK_SPEED, RUBS_EYE, SWEEP, THROW,
    THROWS_BELOW, middle_of_pillar, pillar_on_way,
)
from shared.skills import Way
from shared.units import distance
from shared.world import DIRECTION_VECTORS, Tile, neighbor, tiles_of

STRIKES_FROM = 2.9  # tiles
STRIKES_AT_MOST_FROM = 3.7  # when he cannot come closer
RESTS = (0.5, 1.1)  # seconds after a blow
STEP_HEAD_START = 0.12  # the next step is announced a little earlier, so clients never see a pause
KEEPS_TO_FOE = 1.5  # tiles; another player has to be so much nearer before he turns to them
SPARES_SHEEP_FOR = 2.5  # seconds, until he sends it away
WAITS_AT: Tile = (24, 20)  # behind the fire, while all the players are beaten

BEATEN_HP = 1  # he does not die
ROCKS_AT_FIRST = 2  # at every pile
THINGS_AT_PILE = 5  # rocks, and blows with the club if somebody comes near, before he goes to another one
FOLLOWED_FROM = 4.0  # tiles: a player so near will come after him anyway, so he goes to the nearest pile
AIMS_BESIDE = 1.5  # tiles from the player, if a sheep is too near; still near enough to hurt
MISSES_BY = 5.0  # tiles, if the player has run to a sheep while he was aiming
NOT_ON_HIS_FEET = 2.6  # tiles

FIRE: Way = (EMBERS[0] + (EMBERS[2] - 1) / 2, EMBERS[1] + (EMBERS[3] - 1) / 2)  # its middle, as whole numbers are the middles of tiles
STRIKES_FIRE_FROM = (2.2, 2.9)  # tiles
KNOWS_SOUND_FOR = 1.6  # seconds: so long he is sure enough to strike there
KNOWS_PAIN_FOR = 3.0  # the same for the place from where somebody has hit him
LISTENS_FOR = (0.9, 1.7)  # seconds, in every place where he has found nobody
ONE_STEP = 1.5  # tiles; somebody who has moved farther has not walked
SMELLS = 0.75  # how often he goes toward a player who makes no noise
PASSES_BY = (2.0, 3.0)  # tiles from this player
ROAMS_FROM = 4.0  # tiles; otherwise he goes at least so far
GOES_AROUND_FOR = 5.0  # seconds of his fury; then nobody who stands in his way can stop him
WAITS_FOR_SHEEP = 14.0  # seconds of it, until those by the fire have gone away

TIGHT = frozenset(  # where he does not fit
    (x, y) for x in range(40) for y in range(40) if room_of_giant((x, y)) & (CAVE_BLOCKED | tiles_of(FIREWOOD))
)


@dataclass
class Rock:
    """It is in his hand or in the air."""

    lands_at: float
    end: Way
    pillar: int | None  # the one that it will break


@dataclass
class Sound:
    """The last thing that he knows about the players when he sees nothing."""

    tile: Tile
    known_until: float  # later he goes there, but does not strike


class Polyphemus:
    def __init__(self, world: World, unit: Unit, starts_at: float) -> None:
        self.world = world
        self.unit = unit
        self.busy_until = starts_at
        self.foe_id: str | None = None
        self.most_foes = 1  # who were here at the same time
        self.last_blow = SWEEP  # so the first one is the easier one
        self.held_back_since: float | None = None  # a sheep is in his way
        self.unwanted_sheep: str | None = None  # id of the one that should go away; server/homecoming.py takes care of it

        self.throws = False  # he has lost so much HP that he throws rocks
        self.pile: Tile | None = None  # where he stands or goes to take them
        self.things_done = 0  # at this pile
        self.aims_at: float | None = None  # when he decides where the rock in his hand will fly
        self.target_id: str | None = None  # of this rock
        self.rocks_for: dict[str, int] = {}  # how many each player has already got
        self.rock: Rock | None = None
        self.broken_pillars: set[int] = set()

        self.furious_since: float | None = None  # he has lost so much HP that he goes to strike the fire
        self.smokes_at: float | None = None  # when his club lands in the fire
        self.is_blind = False
        self.deaf_until = 0.0
        self.sound: Sound | None = None
        self.roams_to: Tile | None = None
        self._places: dict[str, Tile] = {}  # of the players at the last moment, to notice their steps
        self._pains: dict[str, int] = {}  # HP that each player had taken away at the last moment

    @property
    def is_beaten(self) -> bool:
        return self.unit.hp <= BEATEN_HP

    def think(self, now: float) -> None:
        foes = [unit for unit in self.world.units.values() if unit.kind == "player" and unit.is_alive]
        if foes:
            self.unit.next_heal_at = now + REST_BEFORE_HEALING  # his wounds do not heal while somebody fights
        if len(foes) > self.most_foes:
            self.most_foes = len(foes)
            self.world.strengthen(self.unit, GIANT_HP_FOR_EACH_HELPER * (len(foes) - 1))
        self.throws |= self.unit.hp <= self.unit.stats.max_hp * THROWS_BELOW
        if self.furious_since is None and self.unit.hp <= self.unit.stats.max_hp * BLIND_BELOW:
            self.furious_since = now
            self.unit.lowest_hp = max(self.unit.hp, BEATEN_HP)  # in his fury he feels nothing, until he begins to listen
        elif self.is_blind and now >= self.deaf_until:
            self.unit.lowest_hp = BEATEN_HP
        self._follow_rock(foes, now)
        if self.smokes_at is not None and now >= self.smokes_at:
            self.smokes_at, self.is_blind = None, True
            self.world.events.append(SmokeEvent())
        self._listen(foes, now)
        if now < self.busy_until - STEP_HEAD_START:
            return
        if not foes:
            self.foe_id = self.held_back_since = self.pile = self.sound = self.roams_to = None
            self.go_to(WAITS_AT, now)
            return
        if self.is_blind:
            self._fight_blind(foes, now)
            return
        if self.furious_since is not None and self._strike_fire(now):
            return
        foe = self._choose_foe(foes)
        if not self.throws or not self._fight_with_rocks(foe, foes, now):
            self._fight(foe.position, foes, now)

    def _choose_foe(self, foes: list[Unit]) -> Unit:
        def away(foe: Unit) -> float:
            return distance(foe.position, self.unit.position) - (KEEPS_TO_FOE if foe.id == self.foe_id else 0)

        foe = min(foes, key=away)
        self.foe_id = foe.id
        return foe

    def _fight(self, foe: Tile, foes: list[Unit], now: float) -> None:
        """foe: where the one is whom he wants to hit. foes: those whom he sees."""
        here = self.unit.position
        blows = self._clean_blows(here, foe)
        away = distance(here, foe)
        if not blows or away > STRIKES_FROM:
            places = self._near_places(foe)
            clean = [tile for tile in places if self._clean_blows(tile, foe)]
            if clean:
                self.held_back_since = None
                self._step_to(clean, now)
                return
            if away > STRIKES_FROM and places:  # he comes closer, even if there is a sheep in his way
                self._step_to(places, now)
        if blows and away <= STRIKES_AT_MOST_FROM:
            self.held_back_since = None
            if now >= self.busy_until:  # he finishes the step first
                self._strike(blows, foe, foes, now)
            return
        self._wait_for_sheep(foe, now)

    def _clean_blows(self, start: Tile, foe: Tile) -> list[int]:
        """Those that hit the player and no sheep."""
        way = (foe[0] - start[0], foe[1] - start[1])
        if way == (0, 0):
            return []
        wool = [tile for unit in self.world.units.values() if unit.kind == "sheep" for tile in unit.body]
        return [
            slot for slot, blow in enumerate(GIANT_BLOWS)
            if blow.can_hit(start, way, foe) and not any(blow.can_hit(start, way, tile) for tile in wool)
        ]

    def _strike(self, blows: list[int], foe: Tile, foes: list[Unit], now: float) -> None:
        way = (foe[0] - self.unit.position[0], foe[1] - self.unit.position[1])
        hit = sum(GIANT_BLOWS[SWEEP].can_hit(self.unit.position, way, other.position) for other in foes)
        if len(blows) > 1:
            blows = [SWEEP] if hit > 1 and self.last_blow == POUND else [slot for slot in blows if slot != self.last_blow or random.random() < 0.3]
        self.last_blow = random.choice(blows or [POUND])
        blow = GIANT_BLOWS[self.last_blow]
        self.world.swing(self.unit, self.last_blow, blow, way, now)
        self.busy_until = now + blow.time + random.uniform(*RESTS)

    def _wait_for_sheep(self, foe: Tile, now: float) -> None:
        if self.held_back_since is None:
            self.held_back_since = now
        elif now >= self.held_back_since + SPARES_SHEEP_FOR:
            self.held_back_since = None
            sheep = [unit for unit in self.world.units.values() if unit.kind == "sheep"]
            nearest = min(sheep, key=lambda unit: distance(unit.position, foe), default=None)
            self.unwanted_sheep = nearest.id if nearest else None

    # --- Rocks ---

    def _fight_with_rocks(self, near: Unit, foes: list[Unit], now: float) -> bool:
        """near: the player who is the nearest. Returns False if somebody does not let him come to any pile."""
        here = self.unit.position
        if self.pile is None or here != self.pile:
            reachable = self._reachable()
            if self.pile not in reachable:
                piles = [tile for tile in ROCK_PILES if tile in reachable and tile != here]
                is_followed = distance(near.position, here) < FOLLOWED_FROM
                self.pile = max(piles, key=lambda tile: -distance(tile, here) if is_followed else distance(tile, near.position), default=None)
                self.things_done = 0
            if self.pile is None:
                return False
            self.go_to(self.pile, now)
            return True
        if now < self.busy_until:  # he finishes the step first
            return True
        blows = self._clean_blows(here, near.position) if distance(here, near.position) <= STRIKES_FROM else []
        if self.things_done >= ROCKS_AT_FIRST and blows:
            self._strike(blows, near.position, foes, now)
        else:
            target = min(foes, key=lambda foe: (self.rocks_for.get(foe.id, 0), distance(foe.position, here)))
            if not self._places_to_hit(target, AIMS_BESIDE):
                self._wait_for_sheep(target.position, now)
                return True
            self._take_rock(target, now)
        self.held_back_since = None
        self.things_done += 1
        if self.things_done >= THINGS_AT_PILE:
            self.pile = None
        return True

    def _take_rock(self, target: Unit, now: float) -> None:
        x, y = self.unit.position
        pile_x, pile_y = ROCK_PILES[x, y]
        self.target_id = target.id
        self.rocks_for[target.id] = self.rocks_for.get(target.id, 0) + 1
        self.world.throw(self.unit, THROW, (pile_x - 0.5 - x, pile_y - 0.5 - y))
        self.aims_at = now + AIMS_AFTER
        self.busy_until = now + ROCK.time + random.uniform(*RESTS)

    def _follow_rock(self, foes: list[Unit], now: float) -> None:
        if self.aims_at is not None and now >= self.aims_at:
            self._aim(foes, self.aims_at)
            self.aims_at = None
        if self.rock and now >= self.rock.lands_at:
            rock, self.rock = self.rock, None
            if rock.pillar is None:
                self.world.land_rock(self.unit, ROCK, rock.end, now)
            else:
                self.broken_pillars.add(rock.pillar)
                self.world.events.append(PillarEvent(pillar=rock.pillar))

    def _aim(self, foes: list[Unit], now: float) -> None:
        target = self.world.units.get(self.target_id)
        if (not target or not target.is_alive) and foes:
            target = self._choose_foe(foes)
        places = self._places_to_hit(target, AIMS_BESIDE) or self._places_to_hit(target, MISSES_BY) if target else []
        here = self.unit.position
        end = places[0] if places else ROCK_PILES[here]  # there is nobody to throw at, so he throws it back
        pillar = pillar_on_way(here, end, self.broken_pillars)
        if pillar is not None:
            end = middle_of_pillar(pillar)
        flies_for = distance(here, end) / ROCK_SPEED
        self.rock = Rock(now - AIMS_AFTER + ROCK.hits_at[0] + flies_for, end, pillar)
        self.world.events.append(RockEvent(id=self.unit.id, end=end, hits_pillar=pillar is not None, flies_for=flies_for))

    def _places_to_hit(self, target: Unit, reach: float) -> list[Way]:
        """Where a rock can fall and hurt no sheep, not farther than this from the player. The nearest one is the first."""
        x, y = target.position
        here = self.unit.position
        wool = [tile for unit in self.world.units.values() if unit.kind == "sheep" for tile in unit.body]
        steps = [step / 2 for step in range(-int(reach * 2), int(reach * 2) + 1)]
        places = sorted(((x + dx, y + dy) for dx in steps for dy in steps if hypot(dx, dy) <= reach), key=lambda place: distance(place, (x, y)))
        return [
            place for place in places
            if distance(place, here) >= NOT_ON_HIS_FEET and (round(place[0]), round(place[1])) not in CAVE_BLOCKED and (
                pillar_on_way(here, place, self.broken_pillars) is not None or all(distance(place, tile) > ROCK.reach for tile in wool)
            )
        ]

    # --- Smoke ---

    def _strike_fire(self, now: float) -> bool:
        """Go to it and strike. Returns False if somebody does not let him come there, but he does not bear that for long."""
        is_patient = now < self.furious_since + GOES_AROUND_FOR
        here = self.unit.position
        nearest, farthest = STRIKES_FIRE_FROM
        if not nearest <= distance(here, FIRE) <= farthest:
            free = self._reachable() if is_patient else {(x, y) for x in range(40) for y in range(40)} - TIGHT
            places = [tile for tile in free if nearest <= distance(tile, FIRE) <= farthest]
            places = [tile for tile in places if not self._sheep_by_fire(tile)] or places
            if places:
                self._step_to(places, now, is_patient)
            return bool(places)
        if self.smokes_at is not None or now < self.busy_until:  # he finishes the step first
            return True
        in_way = self._sheep_by_fire(here)
        if in_way and now < self.furious_since + WAITS_FOR_SHEEP:
            self.unwanted_sheep = in_way
            return True
        blow, way = GIANT_BLOWS[POUND], (FIRE[0] - here[0], FIRE[1] - here[1])
        self.world.swing(self.unit, POUND, blow, way, now)
        self.smokes_at = now + blow.hits_at[0]
        self.busy_until = self.deaf_until = self.smokes_at + RUBS_EYE
        return True

    def _sheep_by_fire(self, start: Tile) -> str | None:
        """The id of one that would be hurt."""
        way = (FIRE[0] - start[0], FIRE[1] - start[1])
        return next((
            unit.id for unit in self.world.units.values()
            if unit.kind == "sheep" and any(GIANT_BLOWS[POUND].can_hit(start, way, tile) for tile in unit.body)
        ), None)

    def _listen(self, foes: list[Unit], now: float) -> None:
        """Notice who has made a step or has hit him."""
        pains = dict(self.unit.lost_to)
        if self.is_blind and foes:
            for foe in sorted(foes, key=lambda foe: -distance(foe.position, self.unit.position)):  # the nearest one is the last
                before = self._places.get(foe.id, foe.position)
                if now >= self.deaf_until and 0 < distance(before, foe.position) <= ONE_STEP:
                    self.sound = Sound(foe.position, now + KNOWS_SOUND_FOR)
            for foe in foes:  # he feels a wound also when he hears nothing
                if pains.get(foe.id, 0) > self._pains.get(foe.id, 0):
                    self.sound = Sound(foe.position, now + KNOWS_PAIN_FOR)
        self._places = {foe.id: foe.position for foe in foes}
        self._pains = pains

    def _fight_blind(self, foes: list[Unit], now: float) -> None:
        here = self.unit.position
        if self.sound:
            self.roams_to = None
            goal = self.sound.tile
            is_sure = now <= self.sound.known_until
            places = self._near_places(goal) if distance(here, goal) > STRIKES_FROM else []
            if places and not is_sure:  # he goes to look there, but will not strike
                self._step_to(places, now)
                return
            if is_sure and goal != here:
                self._fight(goal, [], now)
                if self.unit.skill_hits:  # he has begun to strike
                    self.sound = None
                    self.deaf_until = self.unit.skill_hits[-1].lands_at + DEAF_AFTER
                return
            self.sound = None
            self._stand_and_listen(now)
        elif self.roams_to is None:
            self.roams_to = self._choose_place(foes)
        elif here == self.roams_to:
            self.roams_to = None
            self._stand_and_listen(now)
        else:
            before = here
            self.go_to(self.roams_to, now)
            if self.unit.position == before:  # somebody stands in his way
                self.roams_to = None

    def _stand_and_listen(self, now: float) -> None:
        self.held_back_since = None
        self.busy_until = max(now, self.busy_until) + random.uniform(*LISTENS_FOR)

    def _choose_place(self, foes: list[Unit]) -> Tile | None:
        """Where to look for them. He passes by those who stand still."""
        reachable = self._reachable() - {self.unit.position}
        smelled = random.choice(foes).position
        near = [tile for tile in reachable if PASSES_BY[0] <= distance(tile, smelled) <= PASSES_BY[1]]
        if near and random.random() < SMELLS:
            return random.choice(sorted(near))
        far = [tile for tile in reachable if distance(tile, self.unit.position) >= ROAMS_FROM]
        return random.choice(sorted(far or reachable)) if reachable else None

    # --- Walking ---

    def _blocked(self) -> frozenset[Tile]:
        """Where his body would touch somebody or something."""
        others = {tile for unit in self.world.units.values() if unit is not self.unit and unit.is_alive for tile in unit.body}
        return TIGHT.union(*(room_of_giant(tile) for tile in others))

    def _reachable(self) -> set[Tile]:
        blocked = self._blocked()
        seen, waiting = {self.unit.position}, [self.unit.position]
        while waiting:
            tile = waiting.pop()
            for direction in DIRECTION_VECTORS:
                target = neighbor(tile, direction, blocked)
                if target and target not in seen:
                    seen.add(target)
                    waiting.append(target)
        return seen

    def _near_places(self, foe: Tile) -> list[Tile]:
        """From where his club would reach this player."""
        near = [tile for tile in self._reachable() if tile != self.unit.position and distance(tile, foe) <= STRIKES_AT_MOST_FROM]
        return [tile for tile in near if distance(tile, foe) <= STRIKES_FROM] or near

    def _step_to(self, places: list[Tile], now: float, is_patient: bool = True) -> None:
        self.go_to(min(places, key=lambda tile: distance(tile, self.unit.position)), now, is_patient)

    def go_to(self, tile: Tile, now: float, is_patient: bool = True) -> None:
        """One step. is_patient: he goes around everybody who stands in his way."""
        if now < self.busy_until - STEP_HEAD_START or tile == self.unit.position:
            return
        blocked = self._blocked() if is_patient else TIGHT
        path = find_path(self.unit.position, tile, blocked - {tile} if not is_patient else blocked)
        if path and self.world.move(self.unit, path[0]):
            step = distance((0, 0), DIRECTION_VECTORS[path[0]])
            self.busy_until = max(self.busy_until, now) + step / self.unit.stats.speed

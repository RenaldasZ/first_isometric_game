"""Polyphemus comes home. It begins a little after somebody has entered the empty cave.

It gets dark, he throws firewood in, his sheep walk to their places, he comes after them and rolls the stone over
the opening. When everybody has read what he says, he takes his club and fights, see server/polyphemus.py. Beaten,
he sits down and tells who his father is, and when everybody has read it, he rolls the stone away. When everybody has left, the cave is empty, and the next
player will see it all from the beginning.
"""
from math import inf

from server.messages import CaveEvent
from server.polyphemus import BEATEN_HP, Polyphemus
from server.world import Unit, World
from shared.cave import CAVE_BLOCKED
from shared.homecoming import (
    CLUB_LASTS, CLUB_SIDE, COMES_BACK, FALLS_IN, HIS_TILE, LANE, MIDDLE, RISES_IN, ROLL_TIME, SETS_OFF, SITS_DOWN_IN, STONE_TILE, Stage,
    closed_tiles, has_come, is_way_out_free,
)
from shared.levels import POLYPHEMUS_XP
from shared.pathfinding import find_path
from shared.units import GAITS, STATS, distance
from shared.world import DIRECTION_VECTORS, Direction, Tile

LOOKS_AROUND_FOR = 5.0  # seconds: the player sees the cave in the light of the day
DUSK_LASTS = 11.0
AFTER_WOOD = 2.2  # seconds from the crash until the first sheep
SHEEP_APART = 2.8  # seconds between two of them
HE_FOLLOWS_AFTER = 5.0  # seconds after the last one
LONGEST_FLOCK = 25.0  # seconds after the last one; then he does not wait for those who still stand in his way
BREATHES_FOR = 0.8  # seconds before and after he rolls the stone
SHORTEST_TALK, LONGEST_TALK = 1.5, 75.0  # seconds; he does not wait forever for somebody who does not read
LONGEST_STORY = 150.0  # the same after the fight
LONGEST_WAY = 15.0  # seconds from getting up to the fire; then he does not go around those who stand in his way
SHEEP_APART_AT_LEAST = 3.5  # tiles, when one of them is sent to another place
STEP_HEAD_START = 0.12  # the next step is announced a little earlier, so clients never see a pause
WAITS_FOR = 0.5  # seconds, when somebody stands in the way
OUTSIDE_X = 3  # of the first tile of the sheep: they come out of the dark behind the opening
LANE_STARTS = min(x for x, _ in LANE)
TUNNEL = frozenset((x, MIDDLE + aside) for x in range(-2, LANE_STARTS + 1) for aside in (-1, 0, 1))
HE_STARTS_AT: Tile = (-2, MIDDLE)
PLACES: tuple[Tile, ...] = ((27, 21), (23, 18), (23, 25), (19, 16), (19, 24), (13, 23))  # of the sheep; the farthest goes first


def _has_room(tile: Tile) -> bool:
    x, y = tile
    return tile not in CAVE_BLOCKED and all((x + dx, y + dy) not in CAVE_BLOCKED for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


NARROW = frozenset(  # where a sheep does not go
    (x, y) for x in range(-3, 40) for y in range(40) if (x, y) not in TUNNEL and not _has_room((x, y))
) | closed_tiles("home")

ROOMY = [  # where a sheep can lie down: not on the way to the opening, and with room for its head on every side
    (x, y) for x in range(18, 40) for y in range(40) if (x, y) not in NARROW and (x, y) not in LANE
]


REFUGES: tuple[Tile, ...] = (  # where the sheep go when he begins to throw: from there they never close his way to the rocks
    (21, 17), (22, 21), (16, 22), (18, 15), (18, 18), (13, 23), (27, 17), (24, 25),
)


def _toward(start: Tile, end: Tile) -> Direction:
    """The first step of the straight way."""
    step = tuple((b > a) - (b < a) for a, b in zip(start, end))
    return next(direction for direction, vector in DIRECTION_VECTORS.items() if vector == step)


class Walker:
    """A sheep or the giant on the way to a place. It waits while somebody stands there."""

    def __init__(self, world: World, unit: Unit, goal: Tile, speed: float) -> None:
        self.world, self.unit, self.goal, self.speed = world, unit, goal, speed
        self.next_at = 0.0
        self.asked_at: Tile | None = None  # where it stood when it was last sent away

    @property
    def has_come(self) -> bool:
        return self.unit.position == self.goal

    def think(self, now: float) -> None:
        if self.has_come or now < self.next_at:
            return
        direction = self._choose_way()
        if not direction:
            self.next_at = now + WAITS_FOR
            return
        self.world.wade(self.unit, direction, "trot")
        self.next_at = now + distance((0, 0), DIRECTION_VECTORS[direction]) / self.speed - STEP_HEAD_START

    def _choose_way(self) -> Direction | None:
        x, y = self.unit.position
        if self.unit.kind == "polyphemus":  # he keeps to the middle, where nobody can be in his way
            return _toward((x, y), self.goal if abs(self.goal[0] - x) <= 1 else (self.goal[0], MIDDLE))
        if x < LANE_STARTS:
            return "right"
        others = {tile for unit in self.world.units.values() if unit is not self.unit for tile in unit.body}
        path = find_path(self.unit.position, self.goal, NARROW | others)
        if not path:
            return None
        dx, dy = DIRECTION_VECTORS[path[0]]
        head = (x + 2 * dx, y + 2 * dy)
        return None if head in others else path[0]


class Homecoming:
    def __init__(self, world: World) -> None:
        self.world = world
        self.stage: Stage = "day"
        self.began_at = 0.0
        self.sheep: list[Walker] = []
        self.giant: Walker | None = None
        self.fighter: Polyphemus | None = None  # the same giant, from the moment when he has his club
        self.heard: set[str] = set()  # ids of the players who have read what he says
        self.listeners: set[str] = set()  # those who were there when he told about his father
        self._have_hidden = False  # the sheep, from the rocks
        self._is_empty = True

    def event(self, now: float) -> CaveEvent:
        broken = sorted(self.fighter.broken_pillars) if self.fighter else []
        return CaveEvent(stage=self.stage, seconds=0 if self._is_empty else max(now - self.began_at, 0), broken_pillars=broken, is_smoky=bool(self.fighter and self.fighter.is_blind))

    def hear(self, player: Unit) -> None:
        """The player has read what he says. Whoever reads slowly may finish while he already opens the cave."""
        if self.stage == "home":
            self.heard.add(player.id)
        elif self.stage == "peace" or player.id in self.listeners and has_come(self.stage, "rises"):
            self.heard.add(player.id)
            player.quest = player.quest.after_story()
            self.world.progressed.append(player)

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just beaten him."""
        players = {unit.id for unit in self.world.units.values() if unit.kind == "player"}
        if not players:
            self._empty()
            return []
        if self._is_empty:
            self._is_empty = False
            self.began_at = now
        for walker in (*self.sheep, *((self.giant,) if self.giant and self.stage not in ("fight", "beaten", "peace", "rises") else ())):
            walker.think(now)
        passed = now - self.began_at
        match self.stage:
            case "day" if passed >= LOOKS_AROUND_FOR:
                self._go_on("dusk", now)
            case "dusk" if passed >= DUSK_LASTS:
                self._go_on("wood", now)
            case "wood" if passed >= FALLS_IN + AFTER_WOOD:
                self._go_on("flock", now)
            case "flock":
                self._bring_flock(passed, now)
            case "shut" if passed >= ROLL_TIME + BREATHES_FOR:
                self._walk_home(now)
            case "home" if passed >= LONGEST_TALK or passed >= SHORTEST_TALK and players <= self.heard:
                self.giant.goal = CLUB_SIDE
                self._go_on("club", now)
            case "club" if passed >= CLUB_LASTS:
                self.fighter = Polyphemus(self.world, self.giant.unit, starts_at=now + BREATHES_FOR)
                self.giant.unit.is_calm = False
                self._go_on("fight", now)
            case "club" if passed >= COMES_BACK:
                self.giant.goal = HIS_TILE
            case "fight":
                return self._fight(now)
            case "beaten" if passed >= SITS_DOWN_IN:
                self.heard.clear()
                self._go_on("peace", now)
            case "peace":
                self.listeners |= players
                if passed >= LONGEST_STORY or passed >= SHORTEST_TALK and players <= self.heard:
                    self._go_on("rises", now)
            case "rises" if passed >= RISES_IN:
                self._go_to_fire(passed, now)
            case "dawn" if passed >= SETS_OFF + ROLL_TIME + BREATHES_FOR:
                self._walk_home(now)
        return []

    def _fight(self, now: float) -> list[Unit]:
        self.fighter.think(now)
        if self.fighter.throws and not self._have_hidden:
            self._have_hidden = True
            self._hide_sheep()
        if self.fighter.unwanted_sheep:
            self._send_away(self.fighter.unwanted_sheep)
            self.fighter.unwanted_sheep = None
        if not self.fighter.is_beaten:
            return []
        giant = self.giant.unit
        giant.is_calm, giant.skill_hits = True, []
        self._go_on("beaten", now)
        return self.world.reward(giant, POLYPHEMUS_XP)

    def _send_away(self, sheep_id: str) -> None:
        """To the free place that is the farthest from the players."""
        walker = next(walker for walker in self.sheep if walker.unit.id == sheep_id)
        before, walker.asked_at = walker.asked_at, walker.unit.position
        if not walker.has_come and before != walker.unit.position:
            return  # it is going away already; with a new goal every moment it would only turn around
        others = [other.goal for other in self.sheep if other is not walker]
        players = [unit.position for unit in self.world.units.values() if unit.kind == "player"]
        places = [tile for tile in REFUGES if tile not in (*others, walker.goal)] if self._have_hidden else [
            tile for tile in ROOMY
            if all(distance(tile, goal) >= SHEEP_APART_AT_LEAST for goal in (*others, HIS_TILE))
        ]
        if places:
            walker.goal = max(places, key=lambda tile: min(distance(tile, player) for player in players))

    def _hide_sheep(self) -> None:
        free = list(REFUGES)
        for walker in self.sheep:
            walker.goal = min(free, key=lambda tile: distance(tile, walker.unit.position))
            free.remove(walker.goal)

    def _go_to_fire(self, passed: float, now: float) -> None:
        self.fighter.go_to(HIS_TILE, now, is_patient=passed < RISES_IN + LONGEST_WAY)
        if self.giant.unit.position == HIS_TILE and now >= self.fighter.busy_until:
            self.giant.goal = STONE_TILE
            self.giant.next_at = now
            self._go_on("dawn", now)

    def _go_on(self, stage: Stage, now: float) -> None:
        self.stage, self.began_at = stage, now
        self.world.close(closed_tiles(stage), is_door_shut=not is_way_out_free(stage))
        self.world.events.append(self.event(now))

    def _bring_flock(self, passed: float, now: float) -> None:
        if len(self.sheep) < len(PLACES):
            if passed >= SHEEP_APART * len(self.sheep):
                # They do not walk in one line. On the other side stands the stone.
                y = MIDDLE - len(self.sheep) % 2
                self.sheep.append(self._bring("sheep", (OUTSIDE_X, y), PLACES[len(self.sheep)], GAITS["sheep"]["trot"]))
            return
        since_last = passed - SHEEP_APART * (len(PLACES) - 1)
        if not self.giant:
            is_free = not any(walker.unit.body & LANE for walker in self.sheep)
            if since_last >= HE_FOLLOWS_AFTER and is_free or since_last >= LONGEST_FLOCK:
                self.giant = self._bring("polyphemus", HE_STARTS_AT, STONE_TILE, STATS["polyphemus"].speed)
        elif self._has_stood(now):
            self._go_on("shut", now)

    def _bring(self, kind, tile: Tile, goal: Tile, speed: float) -> Walker:
        unit = self.world.add(Unit(kind, home=tile, respawn_time=inf, looks="right"))
        if kind == "polyphemus":
            unit.is_calm, unit.lowest_hp = True, BEATEN_HP
        return Walker(self.world, unit, goal, speed)

    def _has_stood(self, now: float) -> bool:
        """He has come, and has stood there for a moment."""
        return self.giant.has_come and now >= self.giant.next_at + STEP_HEAD_START + BREATHES_FOR

    def _walk_home(self, now: float) -> None:
        self.giant.goal = HIS_TILE
        if self._has_stood(now):
            self._go_on("home" if self.stage == "shut" else "open", now)

    def _empty(self) -> None:
        """Everybody has left."""
        self._is_empty, self._have_hidden = True, False
        self.fighter = None
        self.heard.clear()
        self.listeners.clear()
        if self.stage == "day":
            return
        for walker in (*self.sheep, *((self.giant,) if self.giant else ())):
            self.world.remove(walker.unit.id)
        self.sheep, self.giant, self.stage = [], None, "day"
        self.world.close(frozenset(), is_door_shut=False)

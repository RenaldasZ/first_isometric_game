"""The Minotaur. He comes when somebody whom Theseus has told about him walks into the dark hall.

First he runs at the players. If they leap over him or step aside, he hits the wall, and that makes him weaker. Then he
puts out the torches. In the end only his name stops him: he listens for a moment, and then breaks a pillar, until the
roof falls. When everybody has left the hall, he goes away after some time, and the next player will meet him from the
beginning. When all is over, those who still wait for him do not keep him there.
"""
import random
from math import inf

from server.charger import Charger, charge_end
from server.messages import ActEvent, MinotaurEvent, NamedEvent, StonesEvent
from server.world import Unit, World
from shared.bull_leap import LATEST, Run, is_time_to_leap
from shared.labyrinth import LABYRINTH_BLOCKED, PILLARS
from shared.levels import ASTERIUS_XP
from shared.minotaur import (
    BELLOWS_FOR, BREAKS_AT, BREAKS_FOR, COMES_FROM, CRASHES, FALLS_FOR, HALL, HALL_GROUND, HEARS_FOR, HP_FOR_CRASH, HP_FOR_PILLAR,
    NAME_DISTANCE, NAME_PAUSE, SKY_LASTS, STONE_HURTS, STONES_FALL_IN, STOPS_AT, Stage, has_come, way_to_pillar,
)
from shared.pathfinding import find_path
from shared.units import SCRAPE_TIME, distance
from shared.world import GRID_HEIGHT, GRID_WIDTH, Tile

RUN_UP = 6.0  # tiles to the player: from a shorter way there would be no time to see him coming
TURNS_FOR = 1.0  # seconds after he has thrown somebody
THROWS = 1.6  # tiles to the side
WAITS_FOR = 45.0  # seconds in an empty hall
LIES_FOR = 12.0  # seconds after everybody has left, when all is over
WEAK_HP = 14  # whoever has more is only thrown aside, however hard the blow
STONE_DAMAGE = (12, 18)
ALL_TILES = frozenset((x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT))
OFF_HALL = ALL_TILES - HALL_GROUND


def end_of_run(start: Tile, target: Tile) -> Tile | None:
    """Through the target and until a wall or a pillar. None if there is no such way: he does not run out of the hall."""
    end = charge_end(start, target, OFF_HALL, runs_past=GRID_WIDTH, shortest=0)
    if not end or end == start:
        return None
    long = distance(start, end)
    beyond = [
        (round(end[0] + (end[0] - start[0]) / long * step), round(end[1] + (end[1] - start[1]) / long * step)) for step in (0.7, 1.0)
    ]
    return end if any(tile in LABYRINTH_BLOCKED for tile in beyond) else None


class Beast(Charger):
    """Him, from the moment when he comes until he lies still."""

    def __init__(self, world: World) -> None:
        unit = Unit("minotaur", home=COMES_FROM, respawn_time=inf, looks="down")
        unit.is_calm, unit.next_heal_at = True, inf
        super().__init__(world, world.add(unit))
        self.runs: Run | None = None
        self.starts_at = 0.0
        self.aims_at: str | None = None
        self.last_target: str | None = None  # when there are several, he runs at them in turn
        self.flying: set[str] = set()  # those who leap over him in this run
        self.hasty: set[str] = set()  # those who have tried too early
        self.has_been_leapt = self.has_thrown = False  # in this run
        self.has_crashed = False  # just now

    def attack(self, players: list[Unit], now: float) -> None:
        if self.runs:
            self._run(now)
        elif not self.is_busy(now) and players:
            self._aim(players, now)

    def leap(self, player: Unit, now: float) -> None:
        """The player has pressed the key. The same rules as in the yard, see server/bull.py."""
        if not player.is_alive or player.id in self.flying | self.hasty or not self.runs or not self.runs.is_at(player.position):
            return
        meets_in = self.runs.meets_in(player.position, now - self.starts_at)
        if meets_in > LATEST:
            self.hasty.add(player.id)
            self.world.hurry(player)
        if is_time_to_leap(meets_in):
            self.flying.add(player.id)
            self.has_been_leapt = True
            self.world.leap(player, self.runs, meets_in)

    def stop(self, now: float, seconds: float) -> None:
        """He forgets what he was doing."""
        if self.runs and now > self.starts_at:
            self.unit.position = self._nearest_free()
        self.runs, self.aims_at, self.unit.is_running = None, None, False
        self.busy_until = now + seconds
        self.arrives_at = now

    def _nearest_free(self) -> Tile:
        return min(HALL_GROUND, key=lambda tile: distance(tile, self.unit.position))

    def walk(self, goal: Tile, now: float, gait) -> bool:
        """One step on the way. Returns True when he is there."""
        if self.unit.position == goal:
            return now >= self.arrives_at
        path = find_path(self.unit.position, goal, LABYRINTH_BLOCKED)
        if path and not self.is_busy(now):
            self._step(path[0], now, gait)
        return False

    def _aim(self, players: list[Unit], now: float) -> None:
        aimed = next((player for player in players if player.id == self.aims_at), None)
        end = end_of_run(self.unit.position, aimed.position) if aimed else None
        if end and distance(self.unit.position, aimed.position) >= RUN_UP - 2:
            self.aims_at, self.last_target = None, aimed.id
            self.runs = Run(self.unit.position, end, "minotaur")
            self.starts_at = now + self.charging.warning
            self.flying, self.hasty = set(), set()
            self.has_been_leapt = self.has_thrown = False
            self.unit.is_running = True
            self.world.charge(self.unit, end)
            return
        self.aims_at = None
        target = min(players, key=lambda player: (player.id == self.last_target, distance(player.position, self.unit.position)))
        if distance(self.unit.position, target.position) < RUN_UP or not end_of_run(self.unit.position, target.position):
            self._find_room(target, now)
        elif now >= self.arrives_at:  # finishes the step first
            self.aims_at = target.id
            self.busy_until = now + 2 * SCRAPE_TIME
            self.world.scrape(self.unit, target)

    def _find_room(self, target: Unit, now: float) -> None:
        """To the nearest place from which he can run at this player."""
        places = [
            tile
            for tile in HALL_GROUND
            if tile != self.unit.position and distance(tile, target.position) >= RUN_UP and end_of_run(tile, target.position)
        ]
        for goal in sorted(places, key=lambda tile: distance(tile, self.unit.position))[:3]:
            path = find_path(self.unit.position, goal, OFF_HALL)
            if path:
                self._step(path[0], now, "run")
                return

    def _run(self, now: float) -> None:
        run, seconds = self.runs, now - self.starts_at
        if seconds <= 0:
            return
        done = run.done(seconds)
        x, y = run.place(done)
        self.unit.position = round(x), round(y)
        for player in list(self.world.units.values()):
            if player.kind != "player" or not player.is_alive or player.id in self.flying:
                continue
            ahead = run.along(player.position) - done
            if -0.5 < ahead < self.stops_before + 0.4 and run.is_at(player.position, self.charging.half_width):
                self.flying.add(player.id)  # once is enough
                self.has_thrown = True
                self.world.toss(player, self.unit, run.way, self._beside(player), now, is_deadly=player.hp <= WEAK_HP)
        if seconds >= run.lasts:
            self.unit.position = run.end
            self.runs, self.unit.is_running = None, False
            if self.has_thrown and not self.has_been_leapt:  # somebody has stopped him, so the wall does not hurt him
                self.busy_until = now + TURNS_FOR
                return
            self.busy_until = now + self.charging.dizzy_time + random.uniform(*self.charge_pause)
            self.has_crashed = True
            self.world.daze(self.unit)

    def _beside(self, player: Unit) -> Tile:
        """Where the player falls: away from the line, on the side where they stood."""
        dx, dy = self.runs.way
        x, y = self.runs.place(self.runs.along(player.position))
        side = 1 if (player.position[0] - x) * -dy + (player.position[1] - y) * dx >= 0 else -1
        for way in (side, -side):
            tile = round(x - dy * way * THROWS + dx * 0.6), round(y + dx * way * THROWS + dy * 0.6)
            if tile in HALL_GROUND:
                return tile
        return player.position


class Minotaur:
    def __init__(self, world: World) -> None:
        self.world = world
        self.stage: Stage = "away"
        self.began_at = 0.0
        self.beast: Beast | None = None
        self.crashes = 0  # in this stage
        self.broken: list[int] = []
        self.fighters: set[str] = set()  # ids of those who have been in the hall while he fought
        self.stones: list[tuple[float, tuple[float, float]]] = []  # when they fall, and where
        self._breaks: tuple[float, int] | None = None  # when he hits a pillar, and which one
        self._bellows: tuple[float, Stage] | None = None  # when, and what begins then
        self._goes_to: int | None = None  # the pillar that he has chosen
        self._hears_until = self._deaf_until = 0.0
        self._empty_since: float | None = None

    def event(self, now: float) -> MinotaurEvent:
        return MinotaurEvent(stage=self.stage, seconds=max(now - self.began_at, 0), broken_pillars=self.broken)

    def think(self, now: float) -> None:
        inside = [unit for unit in self.world.units.values() if unit.kind == "player" and unit.is_alive and unit.position in HALL]
        if self.stage == "away":
            if any(player.quest.awaits_asterius for player in inside):
                self.beast = Beast(self.world)
                self._go_on("comes", now)
            return
        if self._has_been_left(inside, now):
            self._leave()
            return
        self._drop_stones(now)
        passed, beast = now - self.began_at, self.beast
        match self.stage:
            case "comes":
                if beast.walk(STOPS_AT, now, "walk"):
                    self._bellow("horns", now)
            case "horns" | "dark" | "rage":
                self.fighters |= {player.id for player in inside}
                self._fight(inside, now)
            case "falls" if passed >= FALLS_FOR:
                self._go_on("lies", now)
            case "sky" if passed >= SKY_LASTS:
                self._go_on("still", now)

    def leap(self, player: Unit, now: float) -> None:
        if self.beast:
            self.beast.leap(player, now)

    def call_by_name(self, player: Unit, now: float) -> list[Unit]:
        """Somebody has called him: "Asterius". Returns the players whose task has changed."""
        if not player.is_alive or not player.quest.has_met_theseus or player.position not in HALL:
            return []
        if self.stage == "rage" and now >= self._deaf_until and self._goes_to is None and not self._breaks:
            self.beast.stop(now, HEARS_FOR)
            self._hears_until, self._deaf_until = now + HEARS_FOR, now + NAME_PAUSE
            self._act("hear")
            self.world.events.append(NamedEvent(id=player.id, words="Asterijau!"))
        elif self.stage == "lies" and distance(player.position, self.beast.unit.position) <= NAME_DISTANCE:
            self.world.events.append(NamedEvent(id=player.id, words="Asterijau."))
            self.fighters |= {unit.id for unit in self.world.units.values() if unit.kind == "player" and unit.position in HALL}
            self._go_on("sky", now)
            return self._reward()
        return []

    # --- The fight ---

    def _fight(self, inside: list[Unit], now: float) -> None:
        beast = self.beast
        if self._bellows:
            starts_at, stage = self._bellows
            if now >= starts_at:
                self._bellows = None
                self._bellow(stage, now)
            return
        if self.stage == "rage" and self._attend_to_pillars(now):
            return
        beast.attack(inside, now)
        if not beast.has_crashed:
            return
        beast.has_crashed = False
        if self.stage == "rage":
            return
        self.crashes += 1
        self.world.set_hp(beast.unit, beast.unit.hp - HP_FOR_CRASH)
        if self.crashes >= CRASHES:
            # First he comes to his senses.
            self._bellows = now + beast.charging.dizzy_time, "dark" if self.stage == "horns" else "rage"

    def _bellow(self, stage: Stage, now: float) -> None:
        """Every part of the fight begins with it."""
        self._go_on(stage, now)
        self.crashes = 0
        self.beast.busy_until = self._deaf_until = now + BELLOWS_FOR

    def _attend_to_pillars(self, now: float) -> bool:
        """After he has heard his name, he turns to the nearest pillar. Returns False while he still runs at the players."""
        beast = self.beast
        if self._breaks:
            hits_at, pillar = self._breaks
            if now >= hits_at:
                self._breaks = None
                self._break(pillar, now)
            return True
        if self._hears_until:
            if now < self._hears_until:
                return True
            self._hears_until = 0.0
            whole = [pillar for pillar in range(len(PILLARS)) if pillar not in self.broken]
            self._goes_to = min(whole, key=lambda pillar: distance(PILLARS[pillar], beast.unit.position))
        if self._goes_to is None:
            return False
        place, _ = way_to_pillar(beast.unit.position, self._goes_to, OFF_HALL) or (beast.unit.position, [])
        if beast.walk(place, now, "run"):
            self._breaks = now + BREAKS_AT, self._goes_to
            beast.busy_until = now + BREAKS_FOR
            self._act("break", PILLARS[self._goes_to])
            self._goes_to = None
        return True

    def _break(self, pillar: int, now: float) -> None:
        self.broken = [*self.broken, pillar]
        unit = self.beast.unit
        self.world.set_hp(unit, unit.hp - HP_FOR_PILLAR)
        if len(self.broken) < len(PILLARS):
            self.world.events.append(self.event(now))
            self._loosen_stones(now)
            return
        self.stones.clear()
        self.world.set_hp(unit, 1)
        self.beast.stop(now, inf)
        self._go_on("falls", now)

    def _loosen_stones(self, now: float) -> None:
        """They fall where the players are now, and in some other places."""
        places = [player.position for player in self.world.units.values() if player.kind == "player" and player.is_alive and player.position in HALL]
        places += random.sample(sorted(HALL_GROUND), 3)
        self.stones += [(now + STONES_FALL_IN, place) for place in places]
        self.world.events.append(StonesEvent(places=places, falls_in=STONES_FALL_IN))

    def _drop_stones(self, now: float) -> None:
        falling = [place for falls_at, place in self.stones if now >= falls_at]
        self.stones = [stone for stone in self.stones if now < stone[0]]
        for player in list(self.world.units.values()):
            if player.kind == "player" and player.is_alive and any(distance(player.position, place) <= STONE_HURTS for place in falling):
                self.world.hurt(player, random.randint(*STONE_DAMAGE), now)

    def _act(self, name, toward: Tile | None = None) -> None:
        unit = self.beast.unit
        self.world.events.append(ActEvent(id=unit.id, name=name, position=unit.position, toward=toward))

    # --- The stages ---

    def _go_on(self, stage: Stage, now: float) -> None:
        self.stage, self.began_at = stage, now
        self.world.events.append(MinotaurEvent(stage=stage, seconds=0, broken_pillars=self.broken))

    def _reward(self) -> list[Unit]:
        winners = [unit for unit in self.world.units.values() if unit.id in self.fighters and unit.quest.awaits_asterius]
        for unit in winners:
            unit.quest = unit.quest.after_calming()
            self.world.give_xp(unit, ASTERIUS_XP)
        return winners

    def _has_been_left(self, inside: list[Unit], now: float) -> bool:
        if self.stage == "still":  # whoever has come too late must not wait for ever
            inside = [player for player in inside if not player.quest.awaits_asterius]
        if inside:
            self._empty_since = None
            return False
        if self._empty_since is None:
            self._empty_since = now
        is_over = has_come(self.stage, "sky")
        nobody = not any(unit.kind == "player" for unit in self.world.units.values())
        return nobody or now - self._empty_since >= (LIES_FOR if is_over else WAITS_FOR)

    def _leave(self) -> None:
        self.world.remove(self.beast.unit.id)
        world = self.world
        self.__init__(world)
        self.world.events.append(MinotaurEvent(stage="away", seconds=0, broken_pillars=[]))

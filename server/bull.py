"""The bull in the yard of the palace. It walks on the sand, and runs at those whom Ariadne teaches to leap.

It does not turn aside. Whoever meets it at the right moment flies over it, and everybody else gets thrown to the side.
Nobody can hurt it, and it does not kill anybody.
"""
import random
from math import inf

from server.charger import Charger, charge_end
from server.world import Unit, World
from shared.bull_leap import BULL_GROUND, FALLS_FOR, LATEST, Run, is_time_to_leap
from shared.pathfinding import find_path
from shared.units import SCRAPE_TIME, distance
from shared.world import DIRECTION_VECTORS, GRID_HEIGHT, GRID_WIDTH, Tile

HOME: Tile = (24, 23)
STROLL_PAUSE = (4.0, 9.0)  # seconds
STROLLS_FOR = 4.5  # tiles at most
NOTICES_IN = 1.5  # seconds after somebody who learns has come on the sand
RUN_UP = 7.0  # tiles to the player: from a shorter way there would be no time to see it coming
KEEPS_AWAY = 2.0  # tiles from people while it walks
RESTS_FOR = (1.6, 2.6)  # seconds after a run
THROWS = 1.6  # tiles to the side
OFF_SAND = frozenset((x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT)) - BULL_GROUND


class Bull(Charger):
    def __init__(self, world: World) -> None:
        super().__init__(world, world.add(Unit("bull", home=HOME, respawn_time=inf)))
        self.unit.direction = "left"  # nobody is in the game yet, so nobody has to be told
        self.runs: Run | None = None
        self.starts_at = 0.0
        self.aims_at: str | None = None  # the player for whom it scrapes the ground
        self.last_pupil: str | None = None  # when there are several, it runs at them in turn
        self.next_stroll_at = 0.0
        self.goal = HOME  # where it walks
        self.noticed_at: float | None = None  # when somebody who learns came on the sand
        self.flying: set[str] = set()  # those who leap over it in this run
        self.landings: dict[str, float] = {}  # when those who fly will be on the sand
        self.hasty: set[str] = set()  # those who have tried too early; only one try for every run

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just landed and whose task has changed."""
        landed = [player_id for player_id, lands_at in self.landings.items() if now >= lands_at]
        for player_id in landed:
            del self.landings[player_id]
        self._move(now)
        # Whoever has left the game in the air has not landed.
        players = [self.world.units[player_id] for player_id in landed if player_id in self.world.units]
        return [player for player in players if self.world.count_leap(player)]

    def _move(self, now: float) -> None:
        if self.runs:
            self._run(now)
            return
        if self.is_busy(now):
            return
        pupils = self._pupils()
        if not pupils:
            self.aims_at = self.noticed_at = None
            self._walk_about(now)
        elif self.noticed_at is None:
            self.noticed_at = now
            self.busy_until = now + NOTICES_IN
        else:
            self._teach(pupils, now)

    def leap(self, player: Unit, now: float) -> None:
        """The player has pressed the key."""
        if not player.is_alive or not player.quest.has_met_ariadne or player.id in self.flying | self.hasty:
            return
        if not self.runs or not self.runs.is_at(player.position):
            return
        meets_in = self.runs.meets_in(player.position, now - self.starts_at)
        if meets_in > LATEST:
            self.hasty.add(player.id)
            self.world.hurry(player)
        if is_time_to_leap(meets_in):
            self.flying.add(player.id)
            self.landings[player.id] = now + meets_in + FALLS_FOR
            self.world.leap(player, self.runs, meets_in)

    # --- Those who learn ---

    def _pupils(self) -> list[Unit]:
        return [
            unit for unit in self.world.units.values()
            if unit.kind == "player" and unit.is_alive and unit.quest.learns_leap and unit.position in BULL_GROUND
        ]

    def _teach(self, pupils: list[Unit], now: float) -> None:
        aimed = next((pupil for pupil in pupils if pupil.id == self.aims_at), None)
        end = self._end_of_run(aimed) if aimed else None
        if end and distance(self.unit.position, aimed.position) >= RUN_UP - 1:
            self.aims_at, self.last_pupil = None, aimed.id
            self.runs = Run(self.unit.position, end)
            self.starts_at = now + self.charging.warning
            self.flying, self.hasty = set(), set()
            self.unit.is_running = True
            self.world.charge(self.unit, end)
            return
        self.aims_at = None
        pupil = min(pupils, key=lambda p: (p.id == self.last_pupil, distance(p.position, self.unit.position)))
        if distance(self.unit.position, pupil.position) < RUN_UP or not self._end_of_run(pupil):
            self._go_away(pupil, now)
        elif now >= self.arrives_at:  # finishes the step first
            self.aims_at = pupil.id
            self.busy_until = now + 2 * SCRAPE_TIME
            self.world.scrape(self.unit, pupil)

    def _end_of_run(self, pupil: Unit) -> Tile | None:
        return charge_end(self.unit.position, pupil.position, OFF_SAND, self.charging.runs_past, self.charging.shortest)

    def _go_away(self, pupil: Unit, now: float) -> None:
        """To the nearest place from which there is room to run."""
        far = [tile for tile in BULL_GROUND if distance(tile, pupil.position) >= RUN_UP]
        goal = min(far, key=lambda tile: distance(tile, self.unit.position))
        near = {
            tile for tile in BULL_GROUND for unit in self.world.units.values()
            if unit is not self.unit and distance(tile, unit.position) < KEEPS_AWAY
        }
        path = find_path(self.unit.position, goal, OFF_SAND | near) or find_path(self.unit.position, goal, OFF_SAND)
        if path:
            self._step(path[0], now, "run")

    def _walk_about(self, now: float) -> None:
        """A few tiles, and then it stands for some time. It waits for people who are in its way."""
        path = find_path(self.unit.position, self.goal, OFF_SAND)
        if path:
            x, y = self.unit.position
            dx, dy = DIRECTION_VECTORS[path[0]]
            people = [unit for unit in self.world.units.values() if unit is not self.unit]
            if all(distance(unit.position, (x + dx, y + dy)) > KEEPS_AWAY for unit in people):
                self._step(path[0], now, "walk")
                self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
                return
        if now >= self.next_stroll_at:
            self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            self.goal = random.choice([tile for tile in BULL_GROUND if 1 < distance(tile, self.unit.position) <= STROLLS_FOR])

    # --- The run ---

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
            if -0.5 < ahead < self.stops_before + 0.6 and run.is_at(player.position, self.charging.half_width):
                self.flying.add(player.id)  # once is enough
                self.world.toss(player, self.unit, run.way, self._beside(player), now)
        if seconds >= run.lasts:
            self.runs, self.unit.is_running = None, False
            self.busy_until = now + random.uniform(*RESTS_FOR)
            self.world.daze(self.unit)

    def _beside(self, player: Unit) -> Tile:
        """Where the player falls: away from the line, on the side where they stood."""
        dx, dy = self.runs.way
        x, y = self.runs.place(self.runs.along(player.position))
        side = 1 if (player.position[0] - x) * -dy + (player.position[1] - y) * dx >= 0 else -1
        for way in (side, -side):
            tile = round(x - dy * way * THROWS + dx * 0.6), round(y + dx * way * THROWS + dy * 0.6)
            if self.world.place.is_free(tile):
                return tile
        return player.position

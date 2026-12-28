"""A boar or a wolf as seen by this client. It walks like others, but attacks along a straight line, not from tile to tile."""
from dataclasses import replace
from math import hypot

from client.core.unit import Unit
from shared.units import CHARGING, GAITS, Gait, distance
from shared.world import Tile

Place = tuple[float, float]
SETTLE_SPEED = 2.5  # tiles per second


class BeastUnit(Unit):
    def __init__(self, *args, **more) -> None:
        super().__init__(*args, **more)
        self.scrapes_made = 0  # the drawn animal plays a movement whenever one of these grows
        self.gores_made = 0
        self.dazes_made = 0
        self.calls_made = 0  # only the leader of the boars calls the others, and Lycaon howls
        self.added_hp = 0  # HP that came or went without a wound, see change_strength
        self.charging = CHARGING[self.kind]
        self.gait: Gait = "walk"
        self.line: tuple[Place, Tile] | None = None  # where it charges: from, to
        self.starts_in = 0.0  # seconds until it runs along the line
        self._is_dazed_next = False  # the server's animal has already missed, this one still runs

    @property
    def is_charging(self) -> bool:
        return self.line is not None and self.starts_in <= 0

    @property
    def is_moving(self) -> bool:
        return self.is_charging or super().is_moving

    def walk_to(self, tile: Tile, gait: Gait) -> None:
        self.gait = gait
        self.stats = replace(self.stats, speed=GAITS[self.kind][gait])
        self.move_to(tile)

    def scrape(self, target: Unit) -> None:
        self.look_at(target)
        self.scrapes_made += 1

    def call(self) -> None:
        self.calls_made += 1

    def change_strength(self, hp: int, max_hp: int) -> None:
        """More or fewer players fight with the leader now."""
        self.added_hp += hp - self.hp
        self.hp = hp
        self.stats = replace(self.stats, max_hp=max_hp)

    def charge(self, end: Tile) -> None:
        self._steps.clear()
        self.line = (self.tile, end)
        self.starts_in = self.charging.warning
        self._look_toward(end)

    def gore(self, target: Unit, tile: Tile) -> None:
        """It has hit somebody and stopped."""
        self.line = None
        self.look_at(target)
        self.tile = tile
        self.gores_made += 1

    def daze(self, tile: Tile) -> None:
        if self.line:
            self._is_dazed_next = True
        else:
            self.tile = self.position = tile
            self.dazes_made += 1

    def threatens(self, tile: Tile) -> bool:
        """Will it hit whoever stands here?"""
        if not self.line or not self.is_alive:
            return False
        (x, y), end = self.position, self.line[1]
        dx, dy = end[0] - x, end[1] - y
        length = hypot(dx, dy)
        if not length:
            return False
        along = ((tile[0] - x) * dx + (tile[1] - y) * dy) / length
        aside = abs((tile[0] - x) * dy - (tile[1] - y) * dx) / length
        half_width = self.charging.half_width
        return -0.3 < along < length + half_width and aside <= half_width

    def update(self, delta_time: float) -> None:
        if not self.is_alive:
            self._steps.clear()
            self.line = None
            self.pace = 0.0
        elif self.line:
            self.starts_in -= delta_time
            self.pace = 0.0
            if self.starts_in <= 0:
                self._run(delta_time)
            else:
                self._settle(delta_time)
        elif not super().is_moving:
            self.pace = 0.0
            self._settle(delta_time)
        else:
            super().update(delta_time)

    def _settle(self, delta_time: float) -> None:
        """It was stopped between two tiles. Shift it to where the server's animal is, so that its line is true."""
        (x, y), left = self.position, distance(self.position, self.tile)
        part = min(1.0, SETTLE_SPEED * delta_time / left) if left else 1.0
        self.position = (x + (self.tile[0] - x) * part, y + (self.tile[1] - y) * part)

    def _run(self, delta_time: float) -> None:
        end = self.line[1]
        x, y = self.position
        left, step = distance(self.position, end), self.charging.speed * delta_time
        self.pace = 1.0
        if left > step:
            self.position = (x + (end[0] - x) * step / left, y + (end[1] - y) * step / left)
            self.tile = round(self.position[0]), round(self.position[1])
            return
        self.position = self.tile = end
        self.line = None
        if self._is_dazed_next:
            self._is_dazed_next = False
            self.dazes_made += 1

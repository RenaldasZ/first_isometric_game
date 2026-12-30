"""The 3D figure of the bull in the yard. Its movements are made by tools/bull_moves.py."""
from math import cos, radians, sin

from ursina import Vec3, clamp, time

from client.config import BULL_MODEL
from client.core.bull_unit import BullUnit
from client.world.animal import Animal
from client.world.cleanup import destroy_all
from client.world.effects import DRY_DIRT, GOLD, STEP_DUST, DangerLine, Flying
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.units import CHARGING, GAITS

# Tiles per second at which the feet do not slide. tools/convert_bull.py prints them.
WALK_ANIMATION_SPEED, RUN_ANIMATION_SPEED = 0.79, 4.67
HEAD_AT = 1.5  # tiles from the middle of the body; the line starts there
DUST_EVERY = 0.10  # seconds of a run
STEPS_EVERY = {"run": 0.15, "walk": 0.60}  # seconds between the sounds of hooves
SCRAPE_TIME = 1.1  # seconds of that movement
SCRAPES_AT = 0.62  # seconds from its start, when the hoof throws the sand back
SCRAPES_FOR = 1.2  # seconds after it has chosen somebody, if the line does not come


class Bull(Animal):
    model_file = BULL_MODEL
    height = 1.75
    half_width = 1.2
    turn_speed = 4.5  # it is heavy
    loops = {"idle": 1.0, "walk": GAITS["bull"]["walk"] / WALK_ANIMATION_SPEED, "run": 1.0, "scrape": 1.0}
    stepping = ("walk", "run")

    def __init__(self, unit: BullUnit, _ring_color: str) -> None:
        """It has no ring: nobody fights with it."""
        super().__init__(unit)
        self.line = DangerLine(unit.charging.half_width, GOLD)
        self.seen_scrapes = unit.scrapes_made
        self.scrape_time = 99.0  # seconds since it began
        self.dust_time = self.hoof_time = 0.0

    def refresh(self) -> None:
        super().refresh()
        before, self.scrape_time = self.scrape_time, self.scrape_time + time.dt
        if self.unit.scrapes_made != self.seen_scrapes:
            self.seen_scrapes = self.unit.scrapes_made
            before, self.scrape_time = 0.0, 0.0
            self.body.loop("scrape", fromFrame=0, toFrame=self.body.getNumFrames("scrape") - 2)
        move = self._choose_movement()
        self._blend_movements(move)
        if move == "run":
            speed = CHARGING["bull"].speed * self.unit.pace if self.unit.is_charging else GAITS["bull"]["run"]
            self.body.setPlayRate(max(speed / RUN_ANIMATION_SPEED, 0.45), "run")
        if move == "scrape" and (before - SCRAPES_AT) // SCRAPE_TIME != (self.scrape_time - SCRAPES_AT) // SCRAPE_TIME:
            Flying(DRY_DIRT, self._place(0.75))
            Flying(STEP_DUST, self._place(0.6))
            sounds.play("hay", self.position, loudness=0.8, pitch=0.7)
        self._stamp(move)
        if self.unit.line:
            waited = 1 - self.unit.starts_in / self.unit.charging.warning
            self.line.show(self.position, to_3d(*self.unit.line[1]), clamp(waited, 0, 1), HEAD_AT)
        else:
            self.line.hide_line()

    def remove(self) -> None:
        destroy_all(self.line)
        super().remove()

    def _choose_movement(self) -> str:
        unit = self.unit
        if unit.is_charging:
            return "run" if unit.pace > 0.22 or unit.runs_for < 0.5 else "walk"
        if unit.line or self.scrape_time < SCRAPES_FOR:
            return "scrape"
        return unit.gait if unit.is_moving else "idle"

    def _stamp(self, move: str) -> None:
        self.dust_time += time.dt
        self.hoof_time += time.dt
        if move == "run" and self.dust_time >= DUST_EVERY:
            self.dust_time = 0.0
            Flying(STEP_DUST, self._place(-1.0))
        if self.hoof_time >= STEPS_EVERY.get(move, 99.0):
            self.hoof_time = 0.0
            sounds.play("step", self.position, loudness=2.6 if move == "run" else 1.1, pitch=0.6)

    def _place(self, forward: float) -> Vec3:
        """On the ground, this many tiles in front of its middle."""
        angle = radians(self.rotation_y)
        return self.position + Vec3(sin(angle) * forward, 0.05, cos(angle) * forward)

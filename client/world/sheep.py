"""The 3D figure of a sheep. Its movements are made by tools/sheep_moves.py."""
import random
from itertools import cycle

from ursina import time

from client.config import SHEEP_MODEL
from client.core.sheep_unit import SheepUnit
from client.world.animal import Animal
from client.world.sounds import sounds
from shared.units import STATS

WALK_ANIMATION_SPEED = 0.65  # tiles per second at which the feet do not slide; tools/convert_sheep.py prints it
GRAZES_FOR, LOOKS_AROUND_FOR = (8.0, 20.0), (3.0, 7.0)  # seconds, shortest and longest
BLEATS_EVERY = (30.0, 90.0)
BLEAT_TIME = 2.4  # seconds of that movement
MOUTH_OPENS = 0.40  # seconds from its start
VOICES = cycle(("bleat_middle", "bleat_low", "bleat_high"))  # the next sheep gets the next one


class Sheep(Animal):
    model_file = SHEEP_MODEL
    height = 1.5
    half_width = 0.9
    turn_speed = 2.2  # heavy and in no hurry
    loops = {"idle": 1.0, "graze": 1.0, "walk": STATS["sheep"].speed / WALK_ANIMATION_SPEED}
    stepping = ("walk",)
    once = ("bleat",)
    first_move = "graze"

    def __init__(self, unit: SheepUnit, _ring_color: str) -> None:
        """It has no ring: nobody fights with it."""
        super().__init__(unit)
        self.is_grazing = random.random() < 0.7
        self.changes_at = time.monotonic() + random.uniform(*GRAZES_FOR)
        self.voice = next(VOICES)  # it never changes
        self.pitch = random.uniform(0.93, 1.07)
        self.bleats_at = time.monotonic() + random.uniform(3.0, BLEATS_EVERY[1])
        self.bleats_until = 0.0
        for name in self.loops:  # a flock must not move like one sheep
            control = self.body.getAnimControl(name)
            control.pose(random.randrange(self.body.getNumFrames(name) - 1))
            control.loop(False)

    def refresh(self) -> None:
        super().refresh()
        self._blend_movements(self._choose_movement())

    def _choose_movement(self) -> str:
        if self.unit.is_moving:
            self.body.setPlayRate(self.unit.stats.speed / WALK_ANIMATION_SPEED, "walk")
            return "walk"
        now = time.monotonic()
        if now >= self.bleats_at:
            self.bleats_at = now + random.uniform(*BLEATS_EVERY)
            self.bleats_until = now + BLEAT_TIME
            self.body.play("bleat")
            sounds.play(self.voice, self.position, pitch=self.pitch, after=MOUTH_OPENS)
        if now < self.bleats_until:
            return "bleat"
        if now >= self.changes_at:
            self.is_grazing = not self.is_grazing
            self.changes_at = now + random.uniform(*(GRAZES_FOR if self.is_grazing else LOOKS_AROUND_FOR))
        return "graze" if self.is_grazing else "idle"

    def _change_speed(self, wanted: str) -> float:
        if wanted == "bleat":
            return 3
        return 1.3 if wanted == "graze" else 1.8  # the head goes down and up slowly

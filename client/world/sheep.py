"""The 3D figure of a sheep. Its movements are made by tools/sheep_moves.py."""
import random

from ursina import time

from client.config import SHEEP_MODEL
from client.core.sheep_unit import SheepUnit
from client.world.animal import Animal
from shared.units import STATS

WALK_ANIMATION_SPEED = 0.65  # tiles per second at which the feet do not slide; tools/convert_sheep.py prints it
GRAZES_FOR, LOOKS_AROUND_FOR = (8.0, 20.0), (3.0, 7.0)  # seconds, shortest and longest


class Sheep(Animal):
    model_file = SHEEP_MODEL
    height = 1.5
    half_width = 0.9
    turn_speed = 2.2  # heavy and in no hurry
    loops = {"idle": 1.0, "graze": 1.0, "walk": STATS["sheep"].speed / WALK_ANIMATION_SPEED}
    stepping = ("walk",)
    first_move = "graze"

    def __init__(self, unit: SheepUnit, _ring_color: str) -> None:
        """It has no ring: nobody fights with it."""
        super().__init__(unit)
        self.is_grazing = random.random() < 0.7
        self.changes_at = time.monotonic() + random.uniform(*GRAZES_FOR)
        for name in self.loops:  # a flock must not move like one sheep
            control = self.body.getAnimControl(name)
            control.pose(random.randrange(self.body.getNumFrames(name) - 1))
            control.loop(False)

    def refresh(self) -> None:
        super().refresh()
        self._blend_movements(self._choose_movement())

    def _choose_movement(self) -> str:
        if self.unit.is_moving:
            return "walk"
        now = time.monotonic()
        if now >= self.changes_at:
            self.is_grazing = not self.is_grazing
            self.changes_at = now + random.uniform(*(GRAZES_FOR if self.is_grazing else LOOKS_AROUND_FOR))
        return "graze" if self.is_grazing else "idle"

    def _change_speed(self, wanted: str) -> float:
        return 1.3 if wanted == "graze" else 1.8  # the head goes down and up slowly

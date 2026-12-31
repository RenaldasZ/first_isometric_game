"""The ring around a player that shows when to leap over the bull: it shrinks, and when it turns green, it is time."""
from panda3d.core import TransparencyAttrib
from ursina import Entity, color

from client.config import GOLD_COLOR
from client.world.cleanup import set_enabled
from client.world.shapes import ring, to_3d
from shared.bull_leap import LATEST, SOONEST

SHOWN_FROM = 2.6  # seconds until the bull is here
SMALLEST, GROWS = 0.55, 1.15  # tiles, and tiles more for every second before the right moment
READY_COLOR = "#7dff6a"


class LeapSign(Entity):
    def __init__(self) -> None:
        super().__init__(enabled=False)
        self.goal = Entity(parent=self, model=ring(SMALLEST - 0.05, SMALLEST), double_sided=True)
        self.shrinking = Entity(parent=self, model=ring(0.93, 1.0), double_sided=True)
        for part in (self.goal, self.shrinking):
            part.setTransparency(TransparencyAttrib.MAlpha)
            part.setBin("fixed", 6)  # over the golden way of the bull
            part.setDepthTest(False)

    def show(self, place: tuple[float, float], meets_in: float | None) -> None:
        """meets_in: seconds until the bull is where the player leaps; None = it does not run here."""
        is_on = meets_in is not None and SOONEST <= meets_in <= SHOWN_FROM
        set_enabled(self, is_on)
        if not is_on:
            return
        self.position = to_3d(*place, height=0.05)
        is_ready = meets_in <= LATEST
        paint = color.hex(READY_COLOR if is_ready else GOLD_COLOR)
        self.goal.color = self.shrinking.color = paint
        self.goal.alpha = 0.95 if is_ready else 0.45
        self.shrinking.alpha = 0.95 if is_ready else min(0.9, (SHOWN_FROM - meets_in) * 2)
        self.shrinking.scale = SMALLEST + GROWS * max(meets_in - LATEST, 0)

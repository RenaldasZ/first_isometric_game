"""What all animals that fight share: wounds, the red line and the bar over the head."""
from math import cos, radians, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, time

from client.config import ENEMY_HURT_COLOR
from client.core.beast_unit import BeastUnit
from client.world.animal import Animal
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import SPRAY, STEP_DUST, DangerLine, Flying
from client.world.health_bar import HealthBar, show_number
from client.world.shapes import ring, to_3d
from client.world.sounds import sounds
from shared.units import KNOCK_TIME

HEALTH_BAR_TIME = 6.0  # seconds after the last wound


class Beast(Animal):
    """A child class chooses the movements."""

    ring_size = 0.62  # tiles
    head_at = 0.75  # tiles from the middle of the body; the red line starts there
    falls = "die"  # the movement of a beaten one
    body_lands = 0.85  # seconds after the last blow
    has_small_bar = True  # over its head

    def __init__(self, unit: BeastUnit, ring_color: str) -> None:
        super().__init__(unit)
        self.ring = Entity(
            parent=self, model=ring(self.ring_size * self.size, self.ring_size * self.size + 0.06),
            color=color.hex(ring_color), y=0.02, double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)
        self.health_bar = HealthBar(ring_color)
        self.line = DangerLine(unit.charging.half_width)

        self.seen = self._counts()
        self.seen_hp, self.seen_added_hp = unit.hp, unit.added_hp
        self.seen_pushes = unit.pushes_made
        self.scrape_time = self.gore_time = self.dizzy_time = self.wound_time = 99.0  # seconds since each of them
        self.dead_time = 0.0 if unit.is_alive else 99.0
        self.flash = 0.0
        if not unit.is_alive:
            self.move = self.falls
            self.body.pose(self.falls, self.body.getNumFrames(self.falls) - 1)

    @property
    def is_slamming(self) -> bool:
        """The blow on the ground has started but has not landed yet. Most animals cannot do it."""
        return False

    @property
    def is_dizzy(self) -> bool:
        return self.unit.is_alive and self.dizzy_time < self.unit.charging.dizzy_time

    def refresh(self) -> None:
        super().refresh()
        before, self.seen = self.seen, self._counts()
        self._notice_moves(before)
        self._notice_wounds()
        self._blend_movements(self._choose_movement())
        self._live()

        set_enabled(self.ring, self.unit.is_alive and (self.wound_time < HEALTH_BAR_TIME or self.is_highlighted))
        self.health_bar.refresh(
            self.has_small_bar and not self.has_no_signs and self.unit.is_alive and self.wound_time < HEALTH_BAR_TIME,
            self.position + Vec3(0, self.height + 0.35, 0), self.unit.hp / self.unit.stats.max_hp,
        )
        if self.unit.line:
            waited = 1 - self.unit.starts_in / self.unit.charging.warning
            self.line.show(self.position, to_3d(*self.unit.line[1]), clamp(waited, 0, 1), self.head_at * self.size)
        else:
            self.line.hide_line()

    def remove(self) -> None:
        self.health_bar.remove()
        destroy_all(self.line)
        super().remove()

    # --- What every animal does in its own way ---

    def _live(self) -> None:
        """Sounds, dust and whatever else belongs to its movements."""

    def _cry(self) -> None:
        """It has been hit."""

    # --- What has happened ---

    def _counts(self) -> tuple[int, ...]:
        """How many times it did everything that is shown once."""
        return self.unit.scrapes_made, self.unit.gores_made, self.unit.dazes_made

    def _notice_moves(self, before: tuple[int, ...]) -> None:
        """before: the counts in the last picture."""
        self.scrape_time = 0.0 if self.seen[0] != before[0] else self.scrape_time + time.dt
        self.gore_time = 0.0 if self.seen[1] != before[1] else self.gore_time + time.dt
        self.dizzy_time = 0.0 if self.seen[2] != before[2] else self.dizzy_time + time.dt
        if self.unit.pushes_made != self.seen_pushes:  # the wave
            self.seen_pushes = self.unit.pushes_made
            self._forget_moves()
            self.dizzy_time = self.unit.charging.dizzy_time - KNOCK_TIME
            Flying(SPRAY, self.position + Vec3(0, 0.3, 0))

    def _forget_moves(self) -> None:
        """Whatever it was doing, it stops."""
        self.scrape_time = self.gore_time = 99.0

    def _notice_wounds(self) -> None:
        self.wound_time += time.dt
        added = self.unit.added_hp - self.seen_added_hp
        lost = self.seen_hp + added - self.unit.hp
        self.seen_hp, self.seen_added_hp = self.unit.hp, self.unit.added_hp
        if lost > 0:
            self.flash = 1.0
            self.wound_time = 0.0
            sounds.play("hit", self.position)
            self._cry()
            show_number(self.position + Vec3(0, self.height, 0), str(lost), ENEMY_HURT_COLOR, side=0.6)
            if self.unit.is_alive:
                self.body.play("hurt")
        self.flash = max(0.0, self.flash - time.dt * 5)
        self.body.setShaderInput("flash", max(self.flash * 0.45, 0.15 if self.is_highlighted else 0.0))
        if not self.unit.is_alive:
            if self.dead_time == 0.0:
                self.body.play(self.falls)
            before, self.dead_time = self.dead_time, self.dead_time + time.dt
            if before < self.body_lands <= self.dead_time:
                sounds.play("fall", self.position)
                Flying(STEP_DUST, self.position)

    def _place(self, forward: float) -> Vec3:
        """On the ground, this many tiles in front of its middle."""
        angle = radians(self.rotation_y)
        forward *= self.size
        return self.position + Vec3(sin(angle) * forward, 0.05, cos(angle) * forward)

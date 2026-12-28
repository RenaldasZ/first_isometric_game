"""What all animals of the game share: the body with its movements, wounds, the red line and the bar over the head."""
import random
from collections import defaultdict
from collections.abc import Callable
from math import atan2, cos, degrees, radians, sin
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import Filename, TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, time

from client.config import ENEMY_HURT_COLOR
from client.core.beast_unit import BeastUnit
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import STEP_DUST, DangerLine, Flying
from client.world.health_bar import HealthBar, show_number
from client.world.shaders import fur_shader
from client.world.shapes import ring, to_3d
from client.world.sounds import sounds

HEALTH_BAR_TIME = 6.0  # seconds after the last wound

# Bodies for the next ones, because making one takes long.
_spare: defaultdict[Path, list[Actor]] = defaultdict(list)


def make_body(model: Path) -> Actor:
    body = Actor(Filename.fromOsSpecific(str(model)))
    body.setAttrib(fur_shader)
    body.setTwoSided(True)
    body.setH(180)  # the model itself faces -z
    body.setBlend(animBlend=True, frameBlend=True)
    body.setShaderInput("walking", 0.0)
    body.setShaderInput("flash", 0.0)
    body.setShaderInput("bare_color", (0, 0, 0, 0))
    return body


class Beast(Entity):
    """Has the same `unit`, `height`, `refresh` and `remove` as a Character. A child class chooses the movements."""

    model_file: Path
    make_body: Callable[[Path], Actor] = staticmethod(make_body)
    size = 1.0  # compared with the model
    height = 0.95
    half_width = 0.6  # for the mouse
    ring_size = 0.62  # tiles
    head_at = 0.75  # tiles from the middle of the body; the red line starts there
    turn_speed = 9
    loops: dict[str, float] = {}  # movement: how fast it is played
    stepping: tuple[str, ...] = ()  # those of them in which it walks
    once: tuple[str, ...] = ()  # movements that end
    first_move = "idle"
    falls = "die"  # the movement of a beaten one
    body_lands = 0.85  # seconds after the last blow
    has_small_bar = True  # over its head

    @classmethod
    def prepare(cls, count: int) -> None:
        """Make the bodies before they are needed: later it would stop the picture for a moment."""
        while len(_spare[cls.model_file]) < count:
            _spare[cls.model_file].append(cls.make_body(cls.model_file))

    def __init__(self, unit: BeastUnit, ring_color: str) -> None:
        super().__init__()
        self.unit = unit
        spare = _spare[self.model_file]
        self.body = spare.pop() if spare else self.make_body(self.model_file)
        self.body.reparentTo(self)
        self.body.setScale(self.size)
        for name, rate in self.loops.items():
            # Longer legs make longer steps, so they move slower.
            self.body.setPlayRate(rate / self.size if name in self.stepping else rate, name)
            last = self.body.getNumFrames(name) - 1
            self.body.loop(name, fromFrame=0, toFrame=last - 1)
        self.amounts = dict.fromkeys((*self.loops, *self.once), 0.0)  # how much of every movement is visible
        self.move = self.first_move
        self.amounts[self.move] = 1.0

        self.ring = Entity(
            parent=self, model=ring(self.ring_size * self.size, self.ring_size * self.size + 0.06),
            color=color.hex(ring_color), y=0.02, double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)
        self.health_bar = HealthBar(ring_color)
        self.line = DangerLine(unit.charging.half_width)

        self.seen = self._counts()
        self.seen_hp, self.seen_added_hp = unit.hp, unit.added_hp
        self.scrape_time = self.gore_time = self.dizzy_time = self.wound_time = 99.0  # seconds since each of them
        self.dead_time = 0.0 if unit.is_alive else 99.0
        self.has_no_signs = False  # the same as in Character
        self.flash = 0.0
        self.is_highlighted = False  # the mouse is over it
        self.rotation_y = self._wanted_rotation()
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
        self.position = to_3d(*self.unit.position)
        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        if self.unit.is_alive:
            self.rotation_y += turn * min(1, time.dt * self.turn_speed)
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
        self.body.stop()
        for name in self.amounts:
            self.body.setControlEffect(name, 0.0)
        self.body.detachNode()
        _spare[self.model_file].append(self.body)
        destroy_all(self)

    # --- What every animal does in its own way ---

    def _choose_movement(self) -> str:
        raise NotImplementedError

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

    # --- Movements ---

    def _blend_movements(self, wanted: str) -> None:
        change = time.dt * self._change_speed(wanted)
        for name, amount in self.amounts.items():
            self.amounts[name] = amount + clamp((name == wanted) - amount, -change, change)
        whole = sum(self.amounts.values())
        for name, amount in self.amounts.items():
            self.body.setControlEffect(name, amount / whole)
        self.move = wanted

    def _change_speed(self, wanted: str) -> float:
        """How fast this movement takes the place of the others; 1 = in a second."""
        return 3 if wanted in ("idle", "walk") else 9

    def _place(self, forward: float) -> Vec3:
        """On the ground, this many tiles in front of its middle."""
        angle = radians(self.rotation_y)
        forward *= self.size
        return self.position + Vec3(sin(angle) * forward, 0.05, cos(angle) * forward)

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))

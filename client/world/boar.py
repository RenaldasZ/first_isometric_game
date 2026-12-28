"""The 3D figure of a wild boar. Its movements are made by tools/boar_moves.py."""
import random
from collections import defaultdict
from math import atan2, cos, degrees, radians, sin
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import Filename, TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, scene, time

from client.config import BOAR_LEADER_MODEL, BOAR_MODEL, ENEMY_HURT_COLOR
from client.core.boar_unit import BoarUnit
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import DRY_DIRT, STEP_DUST, DangerLine, Flying
from client.world.health_bar import HealthBar, show_number
from client.world.shaders import fur_shader
from client.world.shapes import ring, to_3d
from client.world.sounds import sounds
from shared.units import CALL_TIME, CHARGE_SPEED, CHARGE_WARNING, RUN_SPEED, STATS

# Tiles per second at which the feet do not slide. tools/convert_boar.py prints them.
WALK_ANIMATION_SPEED, RUN_ANIMATION_SPEED = 0.62, 4.0
LOOPS = {  # movement: how fast it is played
    "idle": 1.0, "root": 1.0, "dizzy": 1.0, "scrape": 1.0,
    "walk": STATS["boar"].speed / WALK_ANIMATION_SPEED,
    "run": RUN_SPEED / RUN_ANIMATION_SPEED,
    "charge": CHARGE_SPEED / RUN_ANIMATION_SPEED,
}
STEPPING = ("walk", "run", "charge")
ONCE = ("gore", "hurt", "die")
TUSK_COLOR = (0.42, 0.34, 0.21)
BRONZE_COLOR = (0.17, 0.095, 0.035)
SIGN_COLOR = (0.80, 0.55, 0.22)  # the same metal, but nothing has covered it with dirt
TURN_SPEED = 9
DIGS_FOR, LOOKS_AROUND_FOR = (5.0, 11.0), (3.0, 5.0)  # seconds, shortest and longest
DUST_EVERY = 0.09  # seconds of a charge
STEPS_EVERY = {"run": 0.27, "charge": 0.15}  # seconds between the sounds of hooves
SCRAPES_AT = (0.30, 0.85)  # seconds from the start of scraping, when the hoof throws the ground back
GRUNTS_EVERY = (6.0, 18.0)
HEALTH_BAR_TIME = 6.0  # seconds after the last wound
HEAD_AT = 0.75  # tiles from the middle of the body; the red line starts there
HOOVES_LAND = 1.28  # seconds from the start of the call until it drops back on its front legs

# Bodies for the next ones, because making one takes long.
_spare: defaultdict[Path, list[Actor]] = defaultdict(list)


def _make_body(model: Path) -> Actor:
    body = Actor(Filename.fromOsSpecific(str(model)))
    body.setAttrib(fur_shader)
    body.setTwoSided(True)
    body.setH(180)  # the model itself faces -z
    body.setBlend(animBlend=True, frameBlend=True)
    body.neck = body.exposeJoint(None, "modelRoot", "neck")
    body.setShaderInput("walking", 0.0)
    body.setShaderInput("bare_color", (0, 0, 0, 0))
    for name, paint in (("tusks", TUSK_COLOR), ("collar", BRONZE_COLOR), ("sign", SIGN_COLOR)):
        for part in body.findAllMatches(f"**/{name}*"):
            part.setShaderInput("bare_color", (*paint, 1))
    return body


def prepare_boars(count: int) -> None:
    """Make the bodies before the game starts: later it would stop the picture for a moment."""
    for model, wanted in ((BOAR_MODEL, count), (BOAR_LEADER_MODEL, 1)):
        while len(_spare[model]) < wanted:
            _spare[model].append(_make_body(model))


class Boar(Entity):
    """Has the same `unit`, `height`, `refresh` and `remove` as a Character."""

    model_file = BOAR_MODEL
    size = 1.0  # compared with a usual boar
    height = 0.95
    half_width = 0.6  # for the mouse
    once = ONCE
    body_lands = 0.85  # seconds after the last blow
    voice = 1.0  # smaller = lower
    has_small_bar = True  # over its head

    def __init__(self, unit: BoarUnit, ring_color: str) -> None:
        super().__init__()
        self.unit = unit
        spare = _spare[self.model_file]
        self.body = spare.pop() if spare else _make_body(self.model_file)
        self.body.reparentTo(self)
        self.body.setScale(self.size)
        for name, rate in LOOPS.items():
            # Longer legs make longer steps, so they move slower.
            self.body.setPlayRate(rate / self.size if name in STEPPING else rate, name)
            last = self.body.getNumFrames(name) - 1
            self.body.loop(name, fromFrame=0, toFrame=last - 1)
        self.amounts = dict.fromkeys((*LOOPS, *self.once), 0.0)  # how much of every movement is visible
        self.move = "root"
        self.amounts[self.move] = 1.0
        self.is_digging = random.random() < 0.7
        self.changes_at = time.monotonic() + random.uniform(*DIGS_FOR)
        self.grunts_at = time.monotonic() + random.uniform(*GRUNTS_EVERY)

        self.ring = Entity(
            parent=self, model=ring(0.62 * self.size, 0.62 * self.size + 0.06), color=color.hex(ring_color), y=0.02, double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)
        self.health_bar = HealthBar(ring_color)
        self.line = DangerLine(unit.charging.half_width)

        self.seen = self._counts()
        self.seen_hp, self.seen_added_hp = unit.hp, unit.added_hp
        self.scrape_time = self.gore_time = self.dizzy_time = self.call_time = self.wound_time = 99.0  # seconds since each of them
        self.dead_time = 0.0 if unit.is_alive else 99.0
        self.dust_time = self.hoof_time = 0.0
        self.has_no_signs = False  # the same as in Character
        self.has_stomped = False
        self.flash = 0.0
        self.is_highlighted = False  # the mouse is over it
        self.rotation_y = self._wanted_rotation()
        if not unit.is_alive:
            self.move = "die"
            self.body.pose("die", self.body.getNumFrames("die") - 1)

    @property
    def is_dizzy(self) -> bool:
        return self.unit.is_alive and self.dizzy_time < self.unit.charging.dizzy_time

    def refresh(self) -> None:
        self.position = to_3d(*self.unit.position)
        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        if self.unit.is_alive:
            self.rotation_y += turn * min(1, time.dt * TURN_SPEED)
        self._notice_moves()
        self._notice_wounds()
        self._blend_movements(self._choose_movement())
        self._kick_up_dust()
        self._grunt()

        set_enabled(self.ring, self.unit.is_alive and (self.wound_time < HEALTH_BAR_TIME or self.is_highlighted))
        self.health_bar.refresh(
            self.has_small_bar and not self.has_no_signs and self.unit.is_alive and self.wound_time < HEALTH_BAR_TIME,
            self.position + Vec3(0, self.height + 0.35, 0), self.unit.hp / self.unit.stats.max_hp,
        )
        if self.unit.line:
            waited = 1 - self.unit.starts_in / CHARGE_WARNING
            self.line.show(self.position, to_3d(*self.unit.line[1]), clamp(waited, 0, 1), HEAD_AT * self.size)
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

    # --- What has happened ---

    def _counts(self) -> tuple[int, int, int, int]:
        return self.unit.scrapes_made, self.unit.gores_made, self.unit.dazes_made, self.unit.calls_made

    def _notice_moves(self) -> None:
        before, self.seen = self.seen, self._counts()
        scraped, self.scrape_time = self.scrape_time, self.scrape_time + time.dt
        self.gore_time += time.dt
        self.dizzy_time += time.dt
        called, self.call_time = self.call_time, self.call_time + time.dt
        if self.seen[0] != before[0]:
            scraped, self.scrape_time = -1.0, 0.0
            self.body.loop("scrape", fromFrame=0, toFrame=self.body.getNumFrames("scrape") - 2)
            sounds.play("snort", self.position, pitch=self.voice)
        if self.seen[1] != before[1]:
            self.gore_time = 0.0
            self.body.play("gore", fromFrame=5)  # the head is already low
            sounds.play("snort", self.position, pitch=1.15 * self.voice)
        if self.seen[2] != before[2]:
            self.dizzy_time = 0.0
        if self.seen[3] != before[3]:
            called = self.call_time = 0.0
            self.body.play("call")
            sounds.play("snort", self.position, loudness=2.0, pitch=0.6)
        if called < HOOVES_LAND <= self.call_time and self.unit.is_alive:
            self.has_stomped = True
            sounds.play("fall", self.position, loudness=1.5)
            for forward in (0.25, 0.45):
                Flying(STEP_DUST, self._place(forward))
                Flying(DRY_DIRT, self._place(forward))
        for moment in SCRAPES_AT:
            if scraped < moment <= self.scrape_time and self.unit.is_alive and not self.unit.is_charging:
                Flying(DRY_DIRT, self._place(0.30))
                Flying(STEP_DUST, self._place(0.25))
                sounds.play("hay", self.position, loudness=0.7, pitch=0.8)

    def _notice_wounds(self) -> None:
        self.wound_time += time.dt
        added = self.unit.added_hp - self.seen_added_hp
        lost = self.seen_hp + added - self.unit.hp
        self.seen_hp, self.seen_added_hp = self.unit.hp, self.unit.added_hp
        if lost > 0:
            self.flash = 1.0
            self.wound_time = 0.0
            sounds.play("hit", self.position)
            sounds.play("snort", self.position, loudness=0.8, pitch=self.voice * (1.3 if self.unit.is_alive else 0.85))
            show_number(self.position + Vec3(0, self.height, 0), str(lost), ENEMY_HURT_COLOR, side=0.6)
            if self.unit.is_alive:
                self.body.play("hurt")
        self.flash = max(0.0, self.flash - time.dt * 5)
        self.body.setShaderInput("flash", max(self.flash * 0.45, 0.15 if self.is_highlighted else 0.0))
        if not self.unit.is_alive:
            if self.dead_time == 0.0:
                self.body.play("die")
            before, self.dead_time = self.dead_time, self.dead_time + time.dt
            if before < self.body_lands <= self.dead_time:
                sounds.play("fall", self.position)
                Flying(STEP_DUST, self.position)

    # --- Movements ---

    def _choose_movement(self) -> str:
        unit = self.unit
        if not unit.is_alive:
            return "die"
        if self.call_time < CALL_TIME:
            return "call"
        if self.gore_time < 0.55:
            return "gore"
        if unit.is_charging:
            return "charge"
        if self.is_dizzy:
            return "dizzy"
        if unit.line or self.scrape_time < 1.2:
            return "scrape"
        if self.wound_time < 0.35:
            return "hurt"
        if unit.is_moving:
            return "run" if unit.runs else "walk"
        if self.wound_time < HEALTH_BAR_TIME:
            return "idle"  # watches the one who has hit it
        now = time.monotonic()
        if now >= self.changes_at:
            self.is_digging = not self.is_digging
            self.changes_at = now + random.uniform(*(DIGS_FOR if self.is_digging else LOOKS_AROUND_FOR))
        return "root" if self.is_digging else "idle"

    def _blend_movements(self, wanted: str) -> None:
        change = time.dt * (3 if wanted in ("idle", "root", "walk") else 9)
        for name, amount in self.amounts.items():
            self.amounts[name] = amount + clamp((name == wanted) - amount, -change, change)
        whole = sum(self.amounts.values())
        for name, amount in self.amounts.items():
            self.body.setControlEffect(name, amount / whole)
        self.move = wanted

    def _kick_up_dust(self) -> None:
        self.dust_time += time.dt
        self.hoof_time += time.dt
        if self.unit.is_charging and self.dust_time >= DUST_EVERY:
            self.dust_time = 0.0
            Flying(STEP_DUST, self._place(-0.55))
        if self.unit.is_moving and self.hoof_time >= STEPS_EVERY.get(self.move, 99.0):
            self.hoof_time = 0.0
            sounds.play("step", self.position, loudness=2.2 if self.move == "charge" else 1.3, pitch=0.75 * self.voice)

    def _grunt(self) -> None:
        """A peaceful boar talks to itself while it digs."""
        if time.monotonic() >= self.grunts_at:
            self.grunts_at = time.monotonic() + random.uniform(*GRUNTS_EVERY)
            if self.move in ("root", "idle", "walk"):
                sounds.play("grunt", self.position, pitch=self.voice)

    def _place(self, forward: float) -> Vec3:
        """On the ground, this many tiles in front of its middle."""
        angle = radians(self.rotation_y)
        forward *= self.size
        return self.position + Vec3(sin(angle) * forward, 0.05, cos(angle) * forward)

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))


class BoarLeader(Boar):
    """The old scarred one that leads the herd."""

    model_file = BOAR_LEADER_MODEL
    size = 1.5
    height = 1.6
    half_width = 0.9
    once = (*ONCE, "call")
    body_lands = 1.8
    voice = 0.75
    has_small_bar = False  # the long one at the top of the screen is enough

    @property
    def neck_place(self) -> Vec3:
        """Where his collar is now, even when he lies on his side."""
        return Vec3(*self.body.neck.getPos(scene))

    def takes_stomp(self) -> bool:
        """Has he just dropped on his front legs? Each time it is True only once."""
        was, self.has_stomped = self.has_stomped, False
        return was

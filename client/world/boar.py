"""The 3D figure of a wild boar. Its movements are made by tools/boar_moves.py."""
import random
from pathlib import Path

from direct.actor.Actor import Actor
from ursina import Vec3, scene, time

from client.config import BOAR_LEADER_MODEL, BOAR_MODEL
from client.core.beast_unit import BeastUnit
from client.world.animal import make_body
from client.world.beast import HEALTH_BAR_TIME, Beast
from client.world.effects import DRY_DIRT, STEP_DUST, Flying
from client.world.sounds import sounds
from shared.units import CALL_TIME, CHARGING, GAITS

# Tiles per second at which the feet do not slide. tools/convert_boar.py prints them.
WALK_ANIMATION_SPEED, RUN_ANIMATION_SPEED = 0.62, 4.0
TUSK_COLOR = (0.42, 0.34, 0.21)
BRONZE_COLOR = (0.17, 0.095, 0.035)
SIGN_COLOR = (0.80, 0.55, 0.22)  # the same metal, but nothing has covered it with dirt
DIGS_FOR, LOOKS_AROUND_FOR = (5.0, 11.0), (3.0, 5.0)  # seconds, shortest and longest
DUST_EVERY = 0.09  # seconds of a charge
STEPS_EVERY = {"run": 0.27, "charge": 0.15}  # seconds between the sounds of hooves
SCRAPES_AT = (0.30, 0.85)  # seconds from the start of scraping, when the hoof throws the ground back
GRUNTS_EVERY = (6.0, 18.0)
HOOVES_LAND = 1.28  # seconds from the start of the call until it drops back on its front legs


def _make_body(model: Path) -> Actor:
    body = make_body(model)
    body.neck = body.exposeJoint(None, "modelRoot", "neck")
    for name, paint in (("tusks", TUSK_COLOR), ("collar", BRONZE_COLOR), ("sign", SIGN_COLOR)):
        for part in body.findAllMatches(f"**/{name}*"):
            part.setShaderInput("bare_color", (*paint, 1))
    return body


def prepare_boars(count: int) -> None:
    Boar.prepare(count)
    BoarLeader.prepare(1)


class Boar(Beast):
    model_file = BOAR_MODEL
    make_body = staticmethod(_make_body)
    loops = {
        "idle": 1.0, "root": 1.0, "dizzy": 1.0, "scrape": 1.0,
        "walk": GAITS["boar"]["walk"] / WALK_ANIMATION_SPEED,
        "run": GAITS["boar"]["run"] / RUN_ANIMATION_SPEED,
        "charge": CHARGING["boar"].speed / RUN_ANIMATION_SPEED,
    }
    stepping = ("walk", "run", "charge")
    once = ("gore", "hurt", "die")
    first_move = "root"
    voice = 1.0  # smaller = lower

    def __init__(self, unit: BeastUnit, ring_color: str) -> None:
        super().__init__(unit, ring_color)
        self.is_digging = random.random() < 0.7
        self.changes_at = time.monotonic() + random.uniform(*DIGS_FOR)
        self.grunts_at = time.monotonic() + random.uniform(*GRUNTS_EVERY)
        self.call_time = 99.0  # seconds since it started
        self.dust_time = self.hoof_time = 0.0
        self.has_stomped = False

    # --- What has happened ---

    def _counts(self) -> tuple[int, ...]:
        return *super()._counts(), self.unit.calls_made

    def _notice_moves(self, before: tuple[int, ...]) -> None:
        scraped, called = self.scrape_time, self.call_time
        super()._notice_moves(before)
        self.call_time += time.dt
        if self.seen[0] != before[0]:
            scraped = -1.0
            self.body.loop("scrape", fromFrame=0, toFrame=self.body.getNumFrames("scrape") - 2)
            sounds.play("snort", self.position, pitch=self.voice)
        if self.seen[1] != before[1]:
            self.body.play("gore", fromFrame=5)  # the head is already low
            sounds.play("snort", self.position, pitch=1.15 * self.voice)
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

    def _cry(self) -> None:
        sounds.play("snort", self.position, loudness=0.8, pitch=self.voice * (1.3 if self.unit.is_alive else 0.85))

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
            return unit.gait
        if self.wound_time < HEALTH_BAR_TIME:
            return "idle"  # watches the one who has hit it
        now = time.monotonic()
        if now >= self.changes_at:
            self.is_digging = not self.is_digging
            self.changes_at = now + random.uniform(*(DIGS_FOR if self.is_digging else LOOKS_AROUND_FOR))
        return "root" if self.is_digging else "idle"

    def _change_speed(self, wanted: str) -> float:
        return 3 if wanted == "root" else super()._change_speed(wanted)

    def _live(self) -> None:
        self._kick_up_dust()
        self._grunt()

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


class BoarLeader(Boar):
    """The old scarred one that leads the herd."""

    model_file = BOAR_LEADER_MODEL
    size = 1.5
    height = 1.6
    half_width = 0.9
    once = (*Boar.once, "call")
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

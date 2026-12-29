"""The 3D figure of a wolf. Its movements are made by tools/wolf_moves.py."""
import random
from pathlib import Path

from direct.actor.Actor import Actor
from ursina import Vec3, time

from client.config import WOLF_MODEL
from client.core.beast_unit import BeastUnit
from client.core.unit import Unit
from client.world.animal import make_body
from client.world.beast import Beast
from client.world.effects import STEP_DUST, Flying
from client.world.light import SUN_VIEW
from client.world.shaders import hair_shader
from client.world.sounds import sounds
from shared.units import GAITS, distance

MODEL_FPS = 30
# Tiles per second at which the feet of the model do not slide.
WALK_ANIMATION_SPEED, TROT_ANIMATION_SPEED, RUN_ANIMATION_SPEED = 0.82, 1.98, 5.89
# In the movement "leap", in seconds: when the paws leave the ground, when they land, and the end.
JUMPS, LANDS, LEAP_ENDS = 0.30, 0.70, 1.15
JAW_OPENS = 0.33  # seconds from the start of the movement "bite"; after a leap the jaw is already open
BITE_TIME, HURT_TIME = 1.1, 0.4  # seconds
RESTS_FOR = {"idle": (4.0, 9.0), "sniff": (3.0, 5.0), "howl": (9.0, 9.9)}  # seconds, shortest and longest
HOWLS_EVERY = (25.0, 50.0)  # seconds; one of the whole pack
MOUTH_OPENS = 2.3  # seconds from the start of the movement "howl"
GROWLS_EVERY = (4.0, 9.0)  # seconds; every angry wolf, quietly
YELPS_AFTER = 0.9  # seconds since the last yelp; quick blows would make a siren of it
REST_CHANCES = {"idle": 5, "sniff": 4, "howl": 1}


def _make_body(model: Path) -> Actor:
    body = make_body(model)
    hair = body.find("**/hair*")
    hair.setAttrib(hair_shader)
    hair.hide(SUN_VIEW)  # the body alone has almost the same shadow
    return body


class Wolf(Beast):
    next_howl_at = 0.0  # the same for all of them
    model_file = WOLF_MODEL
    make_body = staticmethod(_make_body)
    size = 1.15
    height = 1.15
    half_width = 0.8  # wider than the wolf, because it is hard to click on something that moves
    ring_size = 0.55
    head_at = 0.7
    turn_speed = 11
    loops = {
        "idle": 1.0, "sniff": 1.0, "howl": 1.0, "snarl": 1.0,
        "walk": GAITS["wolf"]["walk"] / WALK_ANIMATION_SPEED,
        "trot": GAITS["wolf"]["trot"] / TROT_ANIMATION_SPEED,
        "run": GAITS["wolf"]["run"] / RUN_ANIMATION_SPEED,
    }
    stepping = ("walk", "trot", "run")
    once = ("bite", "leap", "hurt", "die")
    body_lands = 0.95
    voice = 1.0  # smaller = lower

    def __init__(self, unit: BeastUnit, ring_color: str) -> None:
        super().__init__(unit, ring_color)
        self.bite_time = 99.0  # seconds since it started
        self.leap_time: float | None = None  # seconds of that movement; None = does not leap
        self.leap_length = 1.0  # tiles
        self.rest = "idle"
        self.rests_until = time.monotonic() + random.uniform(*RESTS_FOR["idle"])
        self.growls_at = 0.0
        self.yelped_at = 0.0
        self.was_angry = False
        for name in self.loops:  # a pack must not move like one wolf
            frame = random.randrange(self.body.getNumFrames(name) - 1)
            self.body.getAnimControl(name).pose(frame)
            self.body.getAnimControl(name).loop(False)

    def watch(self, players: dict[str, Unit]) -> None:
        """Whoever stands still looks at the nearest of those whom the pack hunts."""
        unit = self.unit
        if unit.is_moving or unit.line or self.leap_time is not None or not unit.is_alive:
            return
        hunted = [players[i] for i in unit.came_for if i in players and players[i].is_alive]
        if hunted:
            unit.look_at(min(hunted, key=lambda player: distance(player.position, unit.position)))

    # --- What has happened ---

    def _counts(self) -> tuple[int, ...]:
        return *super()._counts(), self.unit.attacks_made

    def _notice_moves(self, before: tuple[int, ...]) -> None:
        super()._notice_moves(before)
        self.bite_time += time.dt
        if self.seen[0] != before[0]:
            sounds.play("growl", self.position, pitch=self.voice)
        if self.seen[3] != before[3]:
            self._bite(since=0.0)
        if self.seen[1] != before[1]:
            self.leap_time = None
            self._bite(since=JAW_OPENS)
        self._leap()

    def _bite(self, since: float) -> None:
        self.bite_time = since
        sounds.play("growl", self.position, loudness=0.7, pitch=1.2 * self.voice)
        self.body.play("bite", fromFrame=round(since * MODEL_FPS))

    def _leap(self) -> None:
        """The movement follows the way along the line, so the paws land exactly at its end."""
        unit = self.unit
        if not unit.is_alive:
            self.leap_time = None
        elif unit.line:
            (x, y), (end_x, end_y) = unit.position, unit.line[1]
            left = ((end_x - x) ** 2 + (end_y - y) ** 2) ** 0.5
            if not unit.is_charging:
                self.leap_length = max(left, 0.1)
                self.leap_time = max(JUMPS - unit.starts_in, 0.0)
            else:
                self.leap_time = JUMPS + (LANDS - JUMPS) * (1 - min(left / self.leap_length, 1.0))
        elif self.leap_time is not None:
            if self.leap_time < LANDS:
                self.leap_time = LANDS
                sounds.play("step", self.position, loudness=1.6, pitch=0.8)
                Flying(STEP_DUST, self._place(0.4))
            self.leap_time += time.dt
            if self.leap_time >= LEAP_ENDS:
                self.leap_time = None
        if self.leap_time is not None:
            self.body.pose("leap", self.leap_time * MODEL_FPS)

    # --- Movements ---

    def _choose_movement(self) -> str:
        unit = self.unit
        if not unit.is_alive:
            return self.falls
        if self.leap_time is not None:
            return "leap"
        if self.bite_time < BITE_TIME:
            return "bite"
        if self._is_flinching:
            return "hurt"
        if unit.is_moving:
            return unit.gait
        if unit.came_for:
            return "snarl"
        return self._choose_rest()

    @property
    def _is_flinching(self) -> bool:
        return self.wound_time < HURT_TIME

    def _choose_rest(self) -> str:
        now = time.monotonic()
        if now >= self.rests_until:
            self.rest = random.choices(list(REST_CHANCES), REST_CHANCES.values())[0]
            if self.rest == "howl" and now < Wolf.next_howl_at:
                self.rest = "idle"
            self.rests_until = now + random.uniform(*RESTS_FOR[self.rest])
            if self.rest == "howl":
                Wolf.next_howl_at = now + random.uniform(*HOWLS_EVERY)
                self._howl()
        return self.rest

    def _howl(self) -> None:
        sounds.play("howl", self.position, after=MOUTH_OPENS, pitch=self.voice)
        self.body.loop("howl", fromFrame=0, toFrame=self.body.getNumFrames("howl") - 2)

    def _change_speed(self, wanted: str) -> float:
        if wanted in ("sniff", "howl") or self.amounts["howl"] > 0.05 and wanted != self.falls:
            return 2.5  # it sits down and stands up slowly
        return 12 if wanted in ("leap", "bite", "rear", self.falls) else 6

    def _live(self) -> None:
        if self.unit.is_moving:
            self.rest = "idle"  # whoever has just walked does not sit down at once
        now, is_angry = time.monotonic(), bool(self.unit.came_for) and self.unit.is_alive
        if is_angry and not self.was_angry:
            sounds.fade_out("howl")
            self.growls_at = now + random.uniform(0.0, GROWLS_EVERY[0])
        self.was_angry = is_angry
        if is_angry and now >= self.growls_at:
            self.growls_at = now + random.uniform(*GROWLS_EVERY)
            sounds.play("growl", self.position, loudness=0.35, pitch=0.85 * self.voice)

    def _cry(self) -> None:
        now = time.monotonic()
        if not self.unit.is_alive:
            sounds.play("yelp", self.position, pitch=0.8)
        elif now >= self.yelped_at + YELPS_AFTER:
            self.yelped_at = now
            sounds.play("yelp", self.position, loudness=0.8)

"""The 3D figure of the Minotaur. His movements are made by tools/minotaur_moves.py."""
from math import atan2, degrees

from ursina import Entity, Vec3, camera, clamp, scene, time

from client.config import MINOTAUR_MODEL
from client.core.minotaur_unit import MinotaurUnit
from client.world.animal import Animal
from client.world.bodies import follow_joint, let_go, make_person, show_moment
from client.world.cleanup import destroy_all, set_enabled
from client.world.effects import DRY_DIRT, GOLD, STEP_DUST, DangerLine, Flying
from client.world.light_shafts import add_to_picture
from client.world.looks import MINOTAUR
from client.world.shaders import ember_shader
from client.world.shapes import flat_square, to_3d
from client.world.sounds import sounds
from shared.minotaur import BELLOWS_FOR, BREAKS_FOR, FALLS_FOR, HEARS_FOR, LIES_DOWN, LOOKS_UP, SEES_FOR, Stage, is_fighting, opens_toward
from shared.units import CHARGING, GAITS, SCRAPE_TIME

SIZE = 1.35
# Tiles per second at which his feet do not slide, before he is made bigger. See tools/convert_hero.py.
WALK_ANIMATION_SPEED, RUN_ANIMATION_SPEED = 1.8, 1.95
CHARGE_RATE = 1.9  # the legs could not follow the whole speed, and the dust hides it
STEPS_EVERY = {"charge": 0.17, "walk_minotaur": 0.62}  # seconds
DUST_EVERY = 0.08
SCRAPES_AT = 0.5  # seconds from the beginning of that movement
SCRAPES_FOR = 2 * SCRAPE_TIME + 0.3
HEAD_AT = 0.7  # tiles from his middle; the line starts there
FALLS_ON_KNEES = 1.0  # seconds
EYES_AT = (Vec3(0.115, 0.20, 0.17), Vec3(-0.115, 0.20, 0.17))  # from the joint of his head
EYE_SIZE = 0.17


class Minotaur(Animal):
    model_file = MINOTAUR_MODEL
    make_body = staticmethod(lambda _model: make_person(MINOTAUR))
    size = SIZE
    height = 2.0 * SIZE
    half_width = 0.8
    turn_speed = 7
    loops = {
        "idle_minotaur": 1.0, "walk_minotaur": GAITS["minotaur"]["walk"] / WALK_ANIMATION_SPEED, "charge": CHARGE_RATE, "scrape": 1.0,
        "on_hands": 1.0, "see_sky": 1.0,
    }
    stepping = ("walk_minotaur",)
    once = ("crash", "bellow", "break", "hear", "collapse", "look_up", "lie_down")
    first_move = "idle_minotaur"

    def __init__(self, unit: MinotaurUnit, _ring_color: str) -> None:
        super().__init__(unit)
        self.line = DangerLine(unit.charging.half_width, GOLD)
        self.stage: Stage = "away"
        self.seconds = 0.0  # since the stage began
        self.seen_scrapes, self.seen_dazes, self.seen_acts = unit.scrapes_made, unit.dazes_made, unit.acts_made
        self.scrape_time = self.dizzy_time = self.act_time = 99.0  # seconds since each of them
        self.dust_time = self.step_time = 0.0
        self.head = follow_joint(self.body, "Head")
        self.eyes = [Entity(parent=self, model=flat_square(EYE_SIZE, EYE_SIZE), shader=ember_shader, double_sided=True) for _ in EYES_AT]
        for eye in self.eyes:
            add_to_picture(eye, order=6)
        self.shining = 0.0  # his eyes in the dark

    def watch(self, stage: Stage, seconds: float) -> None:
        """Call it before refresh()."""
        self.stage, self.seconds = stage, seconds
        if stage in ("falls", "lies", "sky", "still"):
            self.unit.looks_toward = opens_toward(self.unit.tile)

    @property
    def is_dizzy(self) -> bool:
        return self.dizzy_time < CHARGING["minotaur"].dizzy_time

    def refresh(self) -> None:
        super().refresh()
        self._notice_moves()
        move, moment = self._choose()
        if moment is not None:
            show_moment(self.body, move, moment)
        if move == "walk_minotaur":
            self.body.setPlayRate(GAITS["minotaur"][self.unit.gait] * max(self.unit.pace, 0.4) / WALK_ANIMATION_SPEED / SIZE, move)
        self._blend_movements(move)
        self._stamp(move)
        self._shine()
        if self.unit.line and is_fighting(self.stage):
            waited = 1 - self.unit.starts_in / self.unit.charging.warning
            self.line.show(self.position, to_3d(*self.unit.line[1]), clamp(waited, 0, 1), HEAD_AT)
        else:
            self.line.hide_line()

    def remove(self) -> None:
        destroy_all(self.line)
        let_go(self.body, "Head", self.head)
        super().remove()

    def _notice_moves(self) -> None:
        unit = self.unit
        before = self.scrape_time
        self.scrape_time = 0.0 if unit.scrapes_made != self.seen_scrapes else self.scrape_time + time.dt
        self.dizzy_time = 0.0 if unit.dazes_made != self.seen_dazes else self.dizzy_time + time.dt
        self.act_time = 0.0 if unit.acts_made != self.seen_acts else self.act_time + time.dt
        self.seen_scrapes, self.seen_dazes, self.seen_acts = unit.scrapes_made, unit.dazes_made, unit.acts_made
        if self.scrape_time < SCRAPES_FOR and (before - SCRAPES_AT) // SCRAPE_TIME != (self.scrape_time - SCRAPES_AT) // SCRAPE_TIME:
            Flying(DRY_DIRT, self.position + self.forward * 0.3)
            Flying(STEP_DUST, self.position)
            sounds.play("hay", self.position, loudness=0.9, pitch=0.6)

    def _choose(self) -> tuple[str, float | None]:
        """The movement, and its moment if it does not go on by itself."""
        unit, seconds = self.unit, self.seconds
        match self.stage:
            case "falls" | "lies":
                since = seconds if self.stage == "falls" else seconds + FALLS_FOR
                return ("collapse", since) if since < self.body.getDuration("collapse") else ("on_hands", None)
            case "sky":
                if seconds < LOOKS_UP:
                    return "look_up", seconds
                return ("see_sky", None) if seconds < LOOKS_UP + SEES_FOR else ("lie_down", seconds - LOOKS_UP - SEES_FOR)
            case "still":
                return "lie_down", LIES_DOWN
        if unit.is_charging:
            return "charge", None
        if self.act_time < {"hear": HEARS_FOR, "break": BREAKS_FOR}[unit.act_name]:
            return unit.act_name, self.act_time
        if is_fighting(self.stage) and 0 <= seconds < BELLOWS_FOR:
            return "bellow", seconds
        if self.is_dizzy and self.stage != "rage":
            return "crash", self.dizzy_time
        if unit.line or self.scrape_time < SCRAPES_FOR and not unit.is_moving:
            return "scrape", None
        return ("walk_minotaur" if unit.is_moving else "idle_minotaur"), None

    def _change_speed(self, wanted: str) -> float:
        return 12 if wanted in ("charge", "crash", "break") else 4

    def _stamp(self, move: str) -> None:
        self.dust_time += time.dt
        self.step_time += time.dt
        if move == "charge" and self.dust_time >= DUST_EVERY:
            self.dust_time = 0.0
            Flying(STEP_DUST, self.position - self.forward * 0.4)
        every = STEPS_EVERY.get(move, 99.0)
        if self.step_time >= (every / 1.7 if move == "walk_minotaur" and self.unit.gait == "run" else every):
            self.step_time = 0.0
            Flying(STEP_DUST, self.position + Vec3(0, 0.05, 0))
            sounds.play("boom", self.position, loudness=0.42 if move == "charge" else 0.5, pitch=1.15)

    def _shine(self) -> None:
        """Embers of his eyes, while the torches are out."""
        self.shining = clamp(self.shining + (time.dt if self.stage == "dark" else -time.dt) / 1.2, 0, 1)
        for eye, place in zip(self.eyes, EYES_AT):
            set_enabled(eye, self.shining > 0)
            if self.shining > 0:
                eye.world_position = Vec3(*scene.getRelativePoint(self.head, place)) - camera.forward * 0.45
                eye.world_rotation = camera.rotation
                eye.set_shader_input("strength", self.shining)

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))

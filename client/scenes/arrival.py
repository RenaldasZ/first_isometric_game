"""The first scene of the story: in a stormy night a wave brings a basket, and Aithra finds it.

It is shown before the player makes a character. Any of SKIP_KEYS ends it at once.
"""
from collections.abc import Callable
from dataclasses import dataclass, replace
from math import sin, sqrt

from ursina import Entity, Text, Vec3, camera, clamp, scene, time

from client.scenes.aithra import LOOKS_AT_SEA
from client.ui.curtain import Curtain
from client.world.bodies import loop, show_moment
from client.world.character import HERO_HEIGHT, WALK_ANIMATION_SPEED, Character
from client.world.cleanup import destroy_all, set_enabled
from client.world.cradle import Cradle
from client.world.effects import SPRAY, CameraShake, Flying
from client.world.lantern import Lantern, put_out, shine
from client.world.light import Daylight
from client.world.sea import CALM, Sea, Tide, curve
from client.world.shapes import to_3d
from client.world.sounds import sounds
from client.world.storm import Storm
from client.world.terrain import ground_height
from shared.world import AITHRA_TILE, SPAWN_TILE

OPENING = "Sferijos sala. Audros naktis."
SKIP_KEYS = ("escape", "space", "enter")

# When each part begins, in seconds.
WAVE_AT, WAVE_STOPS_AT, WAVE_LEFT_AT = 2.0, 9.0, 16.0
STORM_ENDS_AT = 9.5
COMES_AT = 11.0  # Aithra
UNCOVERS_AT, UNCOVERED_AT = 78 / 24, 94 / 24  # seconds into her movement "find", see tools/aithra_moves.py
FINDING_TIME = 124 / 24 + 1.2  # she still looks at the child for a while
LIGHTNINGS = (0.7, 3.4, 8.2)

WAVE_STARTS, WAVE_STOPS = -14.0, 7.9  # tiles from the far corner of the map
CREST = 1.2  # tiles
EVERYWHERE = 100.0  # tiles inland: this wave has the same front in the sea and on the land
RIDES_BEHIND = 1.3  # tiles from the front of the wave to the basket
DRIFTS_FROM, DRIFT_SPEED = -8.0, 0.4  # before the wave takes it: tiles from the far corner, tiles per second
DRAFT = 0.07  # tiles of the basket that are under water
SHAKE = 0.03  # tiles
SPRAY_EVERY = 0.12  # seconds

BASKET_TILE = SPAWN_TILE  # it stays where the player will wake up one morning
SHE_COMES_FROM, SHE_STOPS = (-0.2, 10.4), (4.55, 5.45)  # map positions
WALK_SPEED = 1.7  # tiles per second

# While the player makes the character, the basket is empty and stands beside it.
EMPTY_BASKET = (4.35, 5.25)  # map position
FACE_LIGHT = Vec3(3.2, 2.8, 2.4)  # almost white, so the chosen colors are seen as they are


@dataclass(frozen=True)
class View:
    seconds: float
    place: tuple[float, float]  # map position in the middle of the picture
    size: float  # tiles from top to bottom


VIEWS = (
    View(0, (0.8, 0.8), 11), View(3, (1.2, 1.2), 11), View(9, (4.2, 4.2), 8.5), View(13.5, (4.2, 5.2), 6.0),
    View(17.5, (4.75, 5.1), 3.2), View(20, (4.95, 4.95), 2.0), View(60, (4.95, 4.95), 2.0),
)


class Arrival:
    def __init__(
        self, sea: Sea, storm: Storm, shake: CameraShake, daylight: Daylight, aithra: Character,
        on_begin: Callable[[], None], on_end: Callable[[], None],
    ) -> None:
        """Aithra is borrowed from the island, where she stands by the tree. Both functions are called in the dark."""
        self.sea, self.storm, self.shake, self.daylight, self.aithra = sea, storm, shake, daylight, aithra
        self.on_begin, self.on_end = on_begin, on_end
        self.is_playing = True  # the player has not come to making the character yet
        self.is_removed = False
        self.has_begun = False  # the screen is dark, and everything is in its place
        self.age = 0.0  # seconds since the picture was seen
        self.is_seen = False
        self.found_at: float | None = None  # the same clock: she stands by the basket
        self.is_ending = False
        self.next_spray = 0.0
        self.cradle: Cradle | None = None
        self.lantern: Lantern | None = None
        self.hint: Text | None = None
        Curtain(OPENING, when_dark=self._begin, when_opens=self._open)

    # --- The parts ---

    def _begin(self) -> None:
        if self.is_removed:
            return
        self.has_begun = True
        self.on_begin()
        self.daylight.set(True)
        self.storm.start()
        self.cradle = Cradle()
        self.lantern = Lantern()
        self.lantern.enabled = False
        self.hint = Text(
            "Esc: praleisti", parent=camera.ui, origin=(0.5, -0.5), scale=0.8, alpha=0.6,
            position=(camera.aspect_ratio / 2 - 0.03, -0.47),
        )
        unit = self.aithra.unit
        self._usual = unit.stats, self.aithra.move_rate
        unit.stats = replace(unit.stats, speed=WALK_SPEED)
        self.aithra.move_rate = WALK_SPEED / (WALK_ANIMATION_SPEED * self.aithra.look.height / HERO_HEIGHT)
        self.aithra.body.setPlayRate(self.aithra.move_rate, "walk_lantern")
        unit.stand_at(SHE_COMES_FROM)
        for movement in ("walk", "walk_lantern", "idle_lantern"):
            loop(self.aithra.body, movement)
        self.aithra.has_no_signs = True
        self.aithra.enabled = False

    def _open(self) -> None:
        self.is_seen = True

    def press(self, key: str) -> None:
        if key in SKIP_KEYS and self.has_begun:
            self._end()

    def _end(self) -> None:
        if not self.is_ending:
            self.is_ending = True
            Curtain("", when_dark=self._show_empty_basket, fade_time=0.7, dark_time=0.3)

    def _show_empty_basket(self) -> None:
        """The storm is over, and it is time to say what the child will look like."""
        if self.is_removed:
            return
        self.is_playing = False
        self._give_aithra_back()
        self.storm.stop()
        self.sea.show(CALM)
        destroy_all(self.hint)
        self.hint = None
        self.lantern.enabled = False
        self.cradle.child.enabled = False
        self.cradle.uncover(1)
        self.cradle.position, self.cradle.rotation = to_3d(*EMPTY_BASKET), Vec3(0, 20, 0)
        shine(to_3d(*SPAWN_TILE, height=1.75) + Vec3(1.1, 0, -0.75), FACE_LIGHT)
        self.on_end()

    def _give_aithra_back(self) -> None:
        unit = self.aithra.unit
        unit.stats, self.aithra.move_rate = self._usual
        unit.stand_at(AITHRA_TILE)
        unit.looks_toward = LOOKS_AT_SEA
        for movement in ("walk_lantern", "idle_lantern", "find"):
            self.aithra.body.setControlEffect(movement, 0.0)
        self.aithra.acting = {}
        self.aithra.move_amount = 0.0
        self.aithra.has_no_signs = False
        self.aithra.enabled = True
        self.aithra.refresh()

    def remove(self) -> None:
        """The island is again as usual."""
        self.is_removed = True
        if not self.has_begun:
            return
        if self.is_playing:
            self._give_aithra_back()
            self.storm.stop()
            self.sea.show(CALM)
            destroy_all(self.hint)
        destroy_all(self.cradle)
        destroy_all(self.lantern)
        put_out()
        self.daylight.set(False)
        self.is_playing = False

    # --- Every frame ---

    def refresh(self) -> None:
        if not self.has_begun or not self.is_playing:
            return
        before, self.age = self.age, self.age + min(time.dt, 0.1) * self.is_seen
        if before < WAVE_AT <= self.age:
            sounds.play("flood", loudness=0.7, pitch=1.3)
        if any(before < moment <= self.age for moment in LIGHTNINGS):
            self.storm.flash()
        self.storm.refresh(is_wanted=self.age < STORM_ENDS_AT)
        self.sea.show(tide_at(self.age))
        self._float()
        self._splash()
        self._walk_and_find()
        self._look()
        if self.found_at is not None and self.age > self.found_at + FINDING_TIME:
            self._end()

    def _float(self) -> None:
        """The basket rides on the wave, and stays on the sand when the water goes back."""
        along = basket_along(self.age)
        x, z = along / sqrt(2), -along / sqrt(2)
        water, ground = self.sea.height_at(x, z) - DRAFT, ground_height(x, z)
        self.cradle.position = Vec3(x, max(water, ground), z)
        floats = clamp((water - ground) * 6, 0, 1)
        rests = clamp((self.age - WAVE_STOPS_AT + 1.5) / 3, 0, 1)
        turned = 1 - rests * rests * (3 - 2 * rests)
        self.cradle.rotation = (
            9 * floats * sin(self.age * 2.1), -45 + 100 * turned * sin(self.age * 0.45 + 1), 8 * floats * sin(self.age * 1.7 + 1)
        )

    def _splash(self) -> None:
        front = self.sea.tide.front
        if not WAVE_AT < self.age < WAVE_STOPS_AT or front < -6:
            return
        power = clamp((WAVE_STOPS - front) / WAVE_STOPS, 0, 1)
        self.shake.add(SHAKE * power)
        self.next_spray -= time.dt
        if self.next_spray <= 0:
            self.next_spray = SPRAY_EVERY / max(power, 0.3)
            cross = 7 * sin(self.age * 37)  # here and there
            along = front + curve(cross) - 0.5
            x, z = (along + cross) / sqrt(2), (cross - along) / sqrt(2)
            Flying(SPRAY, Vec3(x, self.sea.height_at(x, z), z))

    def _walk_and_find(self) -> None:
        aithra, unit = self.aithra, self.aithra.unit
        if self.age < COMES_AT:
            return
        if not aithra.enabled:
            aithra.enabled = self.lantern.enabled = True
            unit.move_to(SHE_STOPS)
            unit.update(0.01)
            aithra.rotation_y = aithra._wanted_rotation()
        unit.update(time.dt)
        if self.found_at is None and not unit.is_moving:
            self.found_at = self.age
            unit.looks_toward = (1, -1)  # at the basket
        finding = 0.0 if self.found_at is None else self.age - self.found_at
        kneels = clamp(finding / 0.4, 0, 1)
        aithra.acting = {"find": kneels, "walk_lantern": aithra.move_amount, "idle_lantern": 1.0}
        aithra.refresh()
        set_enabled(aithra.ring, False)
        if kneels:
            show_moment(aithra.body, "find", finding)
        aithra.body.update(force=True)
        self.lantern.hang(Vec3(*scene.getRelativePoint(aithra.hand, (0, 0, 0))))
        uncovered = clamp((finding - UNCOVERS_AT) / (UNCOVERED_AT - UNCOVERS_AT), 0, 1)
        self.cradle.uncover(uncovered)
        self.cradle.stir(uncovered)

    def _look(self) -> None:
        place, size = view_at(self.age)
        camera.fov = size
        camera.position = to_3d(*place, height=0.5) - camera.forward * 60
        self.shake.apply()


def tide_at(age: float) -> Tide:
    """One wave: it runs over the shore and goes back."""
    if not WAVE_AT < age < WAVE_LEFT_AT:
        return CALM
    comes = clamp((age - WAVE_AT) / (WAVE_STOPS_AT - WAVE_AT), 0, 1)
    leaves = _gently((age - WAVE_STOPS_AT) / (WAVE_LEFT_AT - WAVE_STOPS_AT))
    front = WAVE_STOPS - (WAVE_STOPS - WAVE_STARTS) * (1 - comes) ** 1.5 - (WAVE_STOPS + 5) * leaves
    strength = _gently(comes * 5) * (1 - leaves)
    return Tide(
        front=front, sea_front=front, ring=EVERYWHERE,
        crest=CREST * strength * clamp((WAVE_STOPS + 1 - front) / WAVE_STOPS, 0, 1), swell=strength,
    )


def basket_along(age: float) -> float:
    """How far the basket has come, in tiles from the far corner of the map. It never goes back."""
    x, y = BASKET_TILE
    end = (x + y + 1) / sqrt(2)
    moment = min(age, WAVE_STOPS_AT)
    ridden = tide_at(moment).front + curve(0) - RIDES_BEHIND
    return min(max(DRIFTS_FROM + DRIFT_SPEED * moment, ridden), end)


def view_at(age: float) -> tuple[tuple[float, float], float]:
    """The camera: which place it looks at, and how many tiles are seen."""
    for old, new in zip(VIEWS, VIEWS[1:]):
        if age <= new.seconds:
            part = _gently((age - old.seconds) / (new.seconds - old.seconds))
            x, y = (a + (b - a) * part for a, b in zip(old.place, new.place))
            return (x, y), old.size + (new.size - old.size) * part
    return VIEWS[-1].place, VIEWS[-1].size


def _gently(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)

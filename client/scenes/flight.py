"""How Icarus flies: he gets up, runs along the path, flies over the clearing, disappears and falls into a bush."""
from math import atan2, degrees, pi, sin

from ursina import Vec3, clamp, time

from client.world.bodies import loop, show_moment
from client.world.bush import make_bush
from client.world.character import RUN_ANIMATION_SPEED, Character
from client.world.cleanup import set_enabled
from client.world.effects import STEP_DUST, Flying
from client.world.feathers import FallingLeaves
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.forest import BUSH_TILE, ICARUS_TILE
from shared.units import distance

Point = tuple[float, float, float]  # x and y on the map, and the height; tiles

RISES_FOR = 4.2  # seconds; the animation is made in tools/icarus_moves.py
STANDS_AT = 0.33  # tiles: he stands up so far in front of the place where he sat
TURNS_FROM, TURNS_UNTIL = 2.0, 2.9  # seconds: he has got up and looks where to run
TAKES_OFF: Point = (33.6, 16.6, 0.0)
# He runs straight there. If the player is in the way, he goes around.
DETOURS: tuple[tuple[Point, ...], ...] = ((), ((36.6, 14.0, 0.0),), ((37.0, 17.0, 0.0),), ((39.4, 16.0, 0.0), (37.4, 17.0, 0.0)))
KEEPS_AWAY = 0.9  # tiles from the player
AIR_WAY: tuple[Point, ...] = (
    TAKES_OFF, (31.0, 19.2, 1.3), (28.0, 22.8, 2.6), (24.8, 25.4, 3.6), (21.6, 25.0, 4.6), (20.6, 21.6, 5.8), (22.4, 17.5, 7.4), (25.0, 13.0, 10.0),
)
RUN_FROM, RUN_TO, AIR_SPEED = 1.2, 4.6, 5.6  # tiles per second
SPEEDS_UP_FOR = 1.0  # seconds
BLENDS_IN = 0.35  # seconds from one movement to the next
BEAT = 0.95  # seconds, see tools/icarus_moves.py
STEP_LENGTH = 0.95  # tiles
NOBODY_SEES_FOR = 2.4  # seconds
FALLS_FOR, FALLS_FROM = 0.95, 10.0  # seconds, tiles
CRACKS_BEFORE = 0.45  # seconds: he breaks the first branch before he can be seen
LIES_HIGH = 0.42  # tiles: the bush holds him
LIES_TOWARD = (-0.1, 1.0)
BUSH_SEEN_FROM = 12.0  # tiles
WATCHED_AFTER = 1.6  # seconds after the fall
CAMERA_LATE = 1.4  # how quickly the camera follows him
BUSH_SHAKES_FOR = 1.4  # seconds


MOVEMENTS = ("sit", "rise", "run_up", "fly", "fall", "lie")


class Curve:
    """A smooth way through some points, at an even speed."""

    def __init__(self, points: list[Point]) -> None:
        ends = [_beyond(points[1], points[0]), *points, _beyond(points[-2], points[-1])]
        self.places = [points[0]]
        for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
            self.places += [_between(a, b, c, d, i / 20) for i in range(1, 21)]
        self.lengths = [0.0]
        for a, b in zip(self.places, self.places[1:]):
            self.lengths.append(self.lengths[-1] + sum((q - p) ** 2 for p, q in zip(a, b)) ** 0.5)

    @property
    def length(self) -> float:
        return self.lengths[-1]

    def at(self, gone: float) -> Point:
        gone = clamp(gone, 0, self.length)
        i = max(next((i for i, length in enumerate(self.lengths) if length >= gone), 1), 1)
        part = (gone - self.lengths[i - 1]) / max(self.lengths[i] - self.lengths[i - 1], 1e-6)
        return tuple(p + (q - p) * part for p, q in zip(self.places[i - 1], self.places[i]))

    def heading(self, gone: float) -> tuple[float, float]:
        (x1, y1, _), (x2, y2, _) = self.at(min(gone, self.length - 0.1)), self.at(min(gone, self.length - 0.1) + 0.1)
        return x2 - x1, y2 - y1


class Flight:
    def __init__(self, character: Character, sits_toward: tuple[float, float]) -> None:
        self.character = character
        self.sits_toward = sits_toward
        self.bush = make_bush(to_3d(*BUSH_TILE))
        self.age: float | None = None  # seconds since he began to get up; None = he does not fly
        self.landed_for = 99.0  # seconds
        self._run = Curve([(*ICARUS_TILE, 0.0), TAKES_OFF])
        self._air = Curve(list(AIR_WAY))
        self._phase, self._phase_age = "rise", 0.0
        self._gone = 0.0  # tiles along the way
        self._shown, self._before, self._changed_for = "sit", "", 99.0  # movements: this one, the last one, seconds between them
        self._sounded = 0  # steps or beats
        self._looked_at: tuple[float, float] | None = None

    @property
    def is_on(self) -> bool:
        return self.age is not None

    @property
    def is_watched(self) -> bool:
        """The camera shows more of the forest."""
        return self.is_on or self.landed_for < WATCHED_AFTER

    @property
    def seen_place(self) -> Vec3 | None:
        """The trees must not hide it. None = there is nothing to see."""
        if not self.is_on or self._phase == "away":
            return None
        return Vec3(self.character.x, max(self.character.y, 0) + 0.9, self.character.z)

    def begin(self, player: tuple[float, float]) -> None:
        self.age, self._looked_at = 0.0, None
        self._shown, self._changed_for = "rise", 99.0
        self._go_over_to("rise")
        start = (*self._standing, 0.0)
        ways = [Curve([start, *via, TAKES_OFF]) for via in DETOURS]
        free = [way for way in ways if min(distance(place[:2], player) for place in way.places) > KEEPS_AWAY]
        self._run = (free or ways)[0]

    def stop(self) -> None:
        """He sits under his tree again."""
        self.age, self.landed_for = None, 99.0
        self._show("sit")
        self._changed_for = 99.0
        self.character.figure.rotation = Vec3(0, 0, 0)

    def stand(self) -> None:
        """He waits on his feet, like everybody else."""
        self.stop()
        self._shown = ""

    def lie_down(self) -> None:
        """He is in the bush, and nobody has to see how he came there."""
        self._show("lie")
        self._changed_for = 99.0
        self._blend()

    def looks_at(self, player: tuple[float, float]) -> tuple[float, float]:
        """Where the camera looks: at him, and then at the bush."""
        if not self.is_on or self._phase in ("away", "fall"):
            goal = BUSH_TILE if distance(BUSH_TILE, player) < BUSH_SEEN_FROM else player
        else:
            x, y, height = self._place()
            goal = x - height * 0.6, y - height * 0.6  # what is high is seen farther up the screen
        if not self._looked_at:
            self._looked_at = goal
        part = min(time.dt * CAMERA_LATE, 1)
        self._looked_at = tuple(now + (wanted - now) * part for now, wanted in zip(self._looked_at, goal))
        return self._looked_at

    # --- Every frame ---

    def refresh(self) -> None:
        """Call it after the character has moved to its usual place."""
        self._shake_bush()
        if not self.is_on:
            self.landed_for += time.dt
            self._changed_for += time.dt
            self._blend()
            return
        self.age += time.dt
        self._phase_age += time.dt
        phases = {"rise": self._rise, "run": self._run_up, "air": self._air_way, "away": self._away, "fall": self._fall}
        phases[self._phase]()
        if self.is_on:
            self._changed_for += time.dt
            self._blend()

    @property
    def _standing(self) -> tuple[float, float]:
        x, y = self.sits_toward
        long = (x * x + y * y) ** 0.5
        return ICARUS_TILE[0] + x / long * STANDS_AT, ICARUS_TILE[1] + y / long * STANDS_AT

    def _place(self) -> Point:
        if self._phase == "rise":
            return (*self._standing, 0.0)
        return (self._run if self._phase == "run" else self._air).at(self._gone)

    def _go_over_to(self, phase: str) -> None:
        self._phase, self._phase_age, self._gone, self._sounded = phase, 0.0, 0.0, 0

    def _rise(self) -> None:
        turned = clamp((self._phase_age - TURNS_FROM) / (TURNS_UNTIL - TURNS_FROM), 0, 1)
        turned = turned * turned * (3 - 2 * turned)
        first, last = _angle(self.sits_toward), _angle(self._run.heading(0))
        self._put(self._place(), first + ((last - first + 180) % 360 - 180) * turned, STANDS_AT)
        show_moment(self.character.body, "rise", self._phase_age)
        if self._phase_age >= RISES_FOR:
            self._go_over_to("run")
            self._show("run_up")

    def _run_up(self) -> None:
        speed = RUN_FROM + (RUN_TO - RUN_FROM) * min(self._phase_age / SPEEDS_UP_FOR, 1)
        self._gone += speed * time.dt
        self.character.body.setPlayRate(speed / RUN_ANIMATION_SPEED, "run_up")
        back = STANDS_AT * max(1 - self._changed_for / BLENDS_IN, 0)  # the first movement ended in front of its beginning
        self._put(self._run.at(self._gone), _angle(self._run.heading(self._gone)), back)
        if self._gone / STEP_LENGTH > self._sounded:
            self._sounded += 1
            sounds.play("step", self.character.position)
        if self._gone >= self._run.length:
            self._go_over_to("air")
            self._show("fly")
            Flying(STEP_DUST, self.character.position + Vec3(0, 0.1, 0))

    def _air_way(self) -> None:
        self._gone += (RUN_TO + (AIR_SPEED - RUN_TO) * min(self._phase_age / SPEEDS_UP_FOR, 1)) * time.dt
        now, soon = _angle(self._air.heading(self._gone)), _angle(self._air.heading(self._gone + 0.8))
        self._put(self._air.at(self._gone), now)
        lean = clamp(((soon - now + 180) % 360 - 180) * 1.4, -32, 32) * min(self._phase_age, 1)
        self.character.figure.rotation_z += (lean - self.character.figure.rotation_z) * min(time.dt * 4, 1)
        if self._phase_age / BEAT > self._sounded:
            self._sounded += 1
            sounds.play("whoosh", self.character.position, loudness=0.5, pitch=0.5)
        if self._gone >= self._air.length:
            self._go_over_to("away")

    def _away(self) -> None:
        set_enabled(self.character, False)
        if self._phase_age >= NOBODY_SEES_FOR - CRACKS_BEFORE and not self._sounded:
            self._sounded = 1
            sounds.play("crack", to_3d(*BUSH_TILE))
            FallingLeaves(BUSH_TILE)
        if self._phase_age >= NOBODY_SEES_FOR:
            self._go_over_to("fall")
            self._show("fall")
            self._changed_for = 99.0
            self.character.figure.rotation = Vec3(0, 0, 0)

    def _fall(self) -> None:
        part = min(self._phase_age / FALLS_FOR, 1)
        self._put((*BUSH_TILE, LIES_HIGH + FALLS_FROM * (1 - part * part)), _angle(LIES_TOWARD) + 60 * (1 - part))
        if part == 1:
            self.age, self.landed_for = None, 0.0
            self._show("lie")
            Flying(STEP_DUST, to_3d(*BUSH_TILE, height=0.3))

    # --- Its parts ---

    def _put(self, place: Point, angle: float, back: float = 0.0) -> None:
        """back: tiles behind this place, so a movement that goes forward by itself ends there."""
        x, y, height = place
        set_enabled(self.character, True)
        self.character.rotation_y = angle
        self.character.position = to_3d(x, y, height=height) - self.character.forward * back
        self.character.position = Vec3(self.character.x, height, self.character.z)

    def _show(self, movement: str) -> None:
        self._before, self._shown, self._changed_for = self._shown, movement, 0.0
        loop(self.character.body, movement)

    def _blend(self) -> None:
        part = clamp(self._changed_for / BLENDS_IN, 0, 1)
        self.character.acting = {self._shown: part} if self._shown else {}
        if part < 1 and self._before:
            self.character.acting[self._before] = 1.0
        for movement in MOVEMENTS:  # what is not named here would go on
            self.character.acting.setdefault(movement, 0.0)

    def _shake_bush(self) -> None:
        part = clamp(self.landed_for / BUSH_SHAKES_FOR, 0, 1)
        shake = sin(part * pi * 7) * (1 - part) ** 2
        self.bush.scale = Vec3(1 + 0.10 * shake, 1 - 0.28 * shake, 1 + 0.10 * shake)


def _angle(way: tuple[float, float]) -> float:
    """How a character is turned to look there."""
    return degrees(atan2(way[0], -way[1]))


def _beyond(inner: Point, end: Point) -> Point:
    return tuple(2 * b - a for a, b in zip(inner, end))


def _between(a: Point, b: Point, c: Point, d: Point, part: float) -> Point:
    """A point between b and c; the way comes from a and goes on to d."""
    return tuple(
        0.5 * (2 * q + (r - p) * part + (2 * p - 5 * q + 4 * r - s) * part ** 2 + (3 * q - p - 3 * r + s) * part ** 3)
        for p, q, r, s in zip(a, b, c, d)
    )

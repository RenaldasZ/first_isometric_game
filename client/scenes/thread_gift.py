"""Ariadne takes the ball of thread from her belt and tosses it to the player, who puts it behind the belt."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, clamp, scene, time

from client.world.bodies import show_moment
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.meshes import MeshBuilder
from client.world.shaders import plain_shader
from client.world.sounds import sounds

# Seconds into her movement; see GIVE_KEYS in tools/ariadne_moves.py.
TAKEN, LETS_GO, TOSS_ENDS = 0.90, 2.92, 4.04
FLIES_FOR = 0.62
# Seconds into the movement of the player; see CATCH_KEYS in tools/hero_catch.py.
CAUGHT, HANDS_PART, HIDDEN, CATCH_ENDS = 0.75, 1.60, 2.25, 2.95
CATCH_STARTS = LETS_GO + FLIES_FOR - CAUGHT
OVER_AT = CATCH_STARTS + CATCH_ENDS
MIXES_IN = 0.25
RISES = 0.35  # tiles over the straight way
SPINS = 260  # degrees per second
RADIUS = 0.036  # tiles, the same as at her belt; see make_thread in tools/ariadne_outfit.py
BIGGER = 1.35  # in the air, or it would be hard to see
VIEW = 3.6  # tiles from top to bottom
WOOL = (0.80, 0.72, 0.56)


def make_ball(parent) -> Entity:
    """Of thread wound around it every way."""
    rng, mesh = random.Random(5), MeshBuilder()
    _add_sphere(mesh, RADIUS * 0.93, tuple(part * 0.60 for part in WOOL))
    for _ in range(26):
        pole = Vec3(rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)).normalized()
        one = pole.cross(Vec3(0.3, 0.2, 1)).normalized()
        two, shift, light = pole.cross(one), rng.uniform(-0.5, 0.5), rng.uniform(0.85, 1.05)
        wide = (1 - shift * shift) ** 0.5
        ways = [(pole * shift + (one * cos(a) + two * sin(a)) * wide).normalized() for a in (2 * pi * i / 24 for i in range(25))]
        _add_loop(mesh, ways, pole, tuple(part * light for part in WOOL))
    ball = Entity(parent=parent, model=mesh.build(), shader=plain_shader, double_sided=True)
    ball.set_shader_input("shine", 0.0)
    return ball


def _add_loop(mesh: MeshBuilder, ways: list[Vec3], pole: Vec3, tint: tuple[float, ...]) -> None:
    """One turn of thread: a low roof over the ball. ways: from its middle."""
    half = pole * 0.0030
    vertices, normals, triangles = [], [], []
    for way in ways:
        vertices += [way * RADIUS * 0.96 - half, way * RADIUS * 1.06, way * RADIUS * 0.96 + half]
        normals += [(way - pole * 0.8).normalized(), way, (way + pole * 0.8).normalized()]
    for i in range(0, len(vertices) - 3, 3):
        for k in (i, i + 1):
            triangles += [k, k + 1, k + 3, k + 1, k + 4, k + 3]
    mesh.add(vertices, normals, [(*tint, 1)] * len(vertices), triangles)


def _add_sphere(mesh: MeshBuilder, radius: float, tint: tuple[float, ...], rows: int = 8, sides: int = 14) -> None:
    ways = [
        Vec3(sin(pi * i / rows) * cos(2 * pi * k / sides), cos(pi * i / rows), sin(pi * i / rows) * sin(2 * pi * k / sides))
        for i in range(rows + 1) for k in range(sides + 1)
    ]
    triangles = []
    for i in range(rows):
        for k in range(sides):
            a = i * (sides + 1) + k
            triangles += [a, a + 1, a + sides + 1, a + 1, a + sides + 2, a + sides + 1]
    mesh.add([way * radius for way in ways], ways, [(*tint, 1)] * len(ways), triangles)


def _smooth(part: float) -> float:
    part = clamp(part, 0, 1)
    return part * part * (3 - 2 * part)


def _shown(now: float, end: float) -> float:
    """How much of a movement of this length is seen at this moment."""
    return _smooth(min(now, end - now) / MIXES_IN)


class ThreadGift:
    view = VIEW

    def __init__(self, giver: Character) -> None:
        self.giver = giver
        self.taker: Character | None = None
        self.age: float | None = None  # seconds; None = not now
        self.ball: Entity | None = None
        self._left = Vec3(0, 0, 0)  # where the ball was when it left her hand

    @property
    def is_on(self) -> bool:
        return self.age is not None

    @property
    def is_off_belt(self) -> bool:
        return self.is_on and self.age >= TAKEN

    @property
    def looks_at(self) -> tuple[float, float]:
        (x, y), (other_x, other_y) = self.giver.unit.position, self.taker.unit.position
        return (x + other_x) / 2 + 0.15, (y + other_y) / 2 + 0.15

    def begin(self, taker: Character) -> None:
        self.age, self.taker = 0.0, taker

    def refresh(self) -> None:
        """Call it before the figure of Ariadne moves."""
        if self.age is None:
            return
        before, self.age = self.age, self.age + time.dt
        if self.age >= OVER_AT:
            self.stop()
            return
        since = self.age - CATCH_STARTS
        self.giver.acting = {"toss": _shown(self.age, TOSS_ENDS)}
        self.taker.acting = {"catch": _shown(since, CATCH_ENDS)}
        if self.age < TOSS_ENDS:
            show_moment(self.giver.body, "toss", self.age)
        if since > 0:
            show_moment(self.taker.body, "catch", since)
        if TAKEN <= self.age and since < HIDDEN:
            self._move_ball(since)
        else:
            self._drop_ball()
        for moment, name, loudness, pitch in (
            (TAKEN, "hay", 0.35, 1.5), (LETS_GO, "whoosh", 0.25, 1.3), (CATCH_STARTS + CAUGHT, "hay", 0.45, 1.2), (CATCH_STARTS + HIDDEN, "gift", 0.35, 1.0),
        ):
            if before < moment <= self.age:
                sounds.play(name, loudness=loudness, pitch=pitch)

    def _move_ball(self, since: float) -> None:
        """since: seconds since the player began to move."""
        if not self.ball:
            self.ball = make_ball(scene)
        flown = clamp((self.age - LETS_GO) / FLIES_FOR, 0, 1)
        if flown == 0:
            self._left = self._place_of(self.giver.hand)
        right = self._place_of(self.taker.hand)
        between = (right + self._place_of(self.taker.other_hand)) / 2
        caught = between + (right - between) * _smooth((since - HANDS_PART + 0.3) / 0.3)
        self.ball.position = self._left + (caught - self._left) * flown + Vec3(0, RISES * 4 * flown * (1 - flown), 0)
        self.ball.scale = 1 + (BIGGER - 1) * _smooth((self.age - TAKEN) / 0.6)
        self.ball.rotation = Vec3(SPINS * FLIES_FOR * flown, self.giver.rotation_y, 0)

    @staticmethod
    def _place_of(hand) -> Vec3:
        return Vec3(*scene.getRelativePoint(hand, (0, 0, 0)))

    def _drop_ball(self) -> None:
        if self.ball:
            destroy_all(self.ball)
            self.ball = None

    def stop(self) -> None:
        """Also when something interrupts it."""
        self._drop_ball()
        if self.age is not None:
            self.giver.acting, self.taker.acting = {"toss": 0.0}, {"catch": 0.0}
        self.age = None

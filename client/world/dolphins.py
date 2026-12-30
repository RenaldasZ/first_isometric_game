"""Common dolphins, which live in the Mediterranean Sea. They swim ahead of the player and show the way to the palace."""
import random
from math import atan2, cos, degrees, hypot, pi, sin

from ursina import Entity, Vec3, clamp, color, lerp, time

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor
from client.world.shaders import dolphin_shader

LENGTH = 2.1  # tiles, from the nose to the tail
SIZES = (1.0, 0.94, 0.62)  # the last one is a calf
# How far along the body, half of its height and width there, and how high the middle is. In tiles.
BODY = (
    (0.000, 0.006, 0.008, -0.045), (0.012, 0.017, 0.022, -0.045), (0.050, 0.022, 0.030, -0.043), (0.090, 0.032, 0.040, -0.038),
    (0.108, 0.052, 0.056, -0.026), (0.130, 0.084, 0.080, -0.006), (0.170, 0.118, 0.108, 0.002), (0.230, 0.150, 0.138, 0.000),
    (0.310, 0.182, 0.166, -0.006), (0.400, 0.198, 0.176, -0.008), (0.500, 0.188, 0.164, -0.004), (0.600, 0.158, 0.130, 0.004),
    (0.700, 0.120, 0.088, 0.010), (0.800, 0.084, 0.048, 0.012), (0.880, 0.056, 0.026, 0.012), (0.940, 0.032, 0.018, 0.012), (0.975, 0.010, 0.012, 0.012),
)
SIDES, ROWS = 32, 64
CAPE: RgbColor = (0.20, 0.235, 0.285)
SAND_SIDE: RgbColor = (0.80, 0.66, 0.42)
GRAY_SIDE: RgbColor = (0.52, 0.56, 0.58)
BELLY: RgbColor = (0.86, 0.86, 0.83)

SPEED, HURRIES = 2.0, 6.5  # tiles per second: usually, and when the player is far away
TURNS = 2.3  # radians per second
BEATS = 1.15  # of the tail in a second, at the usual speed
LEADS_BY = 3.4  # tiles; how far ahead of the player they swim
WAITS_AROUND, PLAYS_AROUND = 1.7, 4.2  # tiles; the circle when they show the way, and later
LOW, HIGH = 1.5, 4.5  # tiles above the sand: beside the player, or the picture would end below them; and over the columns
OVER_HEADS, NEAR_PLAYER = 3.3, (1.0, 2.6)  # how high they pass above the player, and tiles from there
LANE, NEAREST = (18.6, 22.4), 18.6  # x between which they show the way, and the smallest y: farther is the porch


def _mix(first: RgbColor, second: RgbColor, part: float) -> RgbColor:
    part = clamp(part, 0, 1)
    return tuple(a + (b - a) * part for a, b in zip(first, second))


def _body_at(along: float) -> tuple[float, float, float]:
    """Smooth between the rows of BODY."""
    i = next(i for i in range(len(BODY) - 1) if along <= BODY[i + 1][0] or i == len(BODY) - 2)
    before, a, b, after = BODY[max(i - 1, 0)], BODY[i], BODY[i + 1], BODY[min(i + 2, len(BODY) - 1)]
    t = clamp((along - a[0]) / (b[0] - a[0]), 0, 1)

    def smooth(n: int) -> float:
        wide = b[0] - a[0]
        start = (b[n] - before[n]) / (b[0] - before[0]) * wide
        end = (after[n] - a[n]) / (after[0] - a[0]) * wide
        return (2 * t**3 - 3 * t**2 + 1) * a[n] + (t**3 - 2 * t**2 + t) * start + (3 * t**2 - 2 * t**3) * b[n] + (t**3 - t**2) * end

    return smooth(1), smooth(2), smooth(3)


def _skin(along: float, up: float) -> RgbColor:
    """The pattern like an hourglass. up: 1 = the middle of the back, -1 = the middle of the belly."""
    cape_edge = 0.62 - 0.70 * max(1 - abs(along - 0.46) / 0.20, 0)  # the dark back comes down under the fin
    belly_edge = -0.42 - 0.35 * clamp((along - 0.62) / 0.2, 0, 1)
    side = _mix(SAND_SIDE, GRAY_SIDE, (along - 0.42) / 0.10)
    tint = _mix(side, CAPE, (up - cape_edge) / 0.10)
    tint = _mix(tint, BELLY, (belly_edge - up) / 0.12)
    if along < 0.12:  # the beak is dark above and pale below
        tint = _mix(BELLY, CAPE, (up + 0.12) / 0.12)
    if 0.12 <= along < 0.27:  # a dark line from the beak to the flipper
        tint = _mix(tint, CAPE, 1 - abs(up + 0.36 + (along - 0.12) * 1.3) / 0.10)
    if along > 0.80:
        tint = _mix(tint, CAPE, (along - 0.80) / 0.12)
    return tint


def _add_grid(mesh: MeshBuilder, point, middle, tint, rows: int, sides: int) -> None:
    """point(row, side) and middle(row), both from 0 to 1. The surface looks away from the middle."""
    places = [[point(i / rows, j / sides) for j in range(sides)] for i in range(rows + 1)]
    vertices, normals, colors, triangles = [], [], [], []
    for i in range(rows + 1):
        center = middle(i / rows)
        for j in range(sides + 1):
            place, at = places[i][j % sides], j % sides
            along = places[min(i + 1, rows)][at] - places[max(i - 1, 0)][at]
            normal = along.cross(places[i][(at + 1) % sides] - places[i][at - 1])
            normal = normal.normalized() if normal.length() > 1e-9 else Vec3(0, 0, 1 if i < rows / 2 else -1)
            vertices.append(place)
            normals.append(normal if normal.dot(place - center) >= 0 else -normal)
            colors.append(color.rgba(*tint(i / rows, j / sides), 1))
    for i in range(rows):
        for j in range(sides):
            a = i * (sides + 1) + j
            triangles += [a, a + 1, a + sides + 1, a + 1, a + sides + 2, a + sides + 1]
    mesh.add(vertices, normals, colors, triangles)


def _add_fin(mesh: MeshBuilder, root: Vec3, out: Vec3, long: float, wide: float, back: float, thick: float, tint: RgbColor) -> None:
    """A thin curved fin. out: where it goes; wide: along the body at its root; back: how far its tip is swept toward the tail."""
    flat = out.cross(Vec3(0, 0, 1)).normalized()

    def middle(u: float) -> Vec3:
        return root + out * long * u + Vec3(0, 0, -back * u ** 1.6 - wide * 0.5 * (1 - u))

    def point(u: float, v: float) -> Vec3:
        chord, angle = wide * max(1 - u ** 1.7, 0) ** 0.75, 2 * pi * v
        forward = cos(angle) * 0.5
        return middle(u) + Vec3(0, 0, forward * chord) + flat * sin(angle) * thick * (1 - 0.75 * u) * (0.65 + forward * 0.7) * min(chord / wide * 3, 1)

    _add_grid(mesh, point, middle, lambda u, v: tint, 14, 16)


def _make_body() -> MeshBuilder:
    mesh = MeshBuilder()

    def row(u: float) -> float:
        return u ** 1.35 * BODY[-1][0]  # more rows at the head

    def middle(u: float) -> Vec3:
        return Vec3(0, _body_at(row(u))[2], LENGTH * (0.5 - row(u)))

    def point(u: float, v: float) -> Vec3:
        tall, wide, _ = _body_at(row(u))
        return middle(u) + Vec3(sin(2 * pi * v) * wide, cos(2 * pi * v) * tall, 0)

    _add_grid(mesh, point, middle, lambda u, v: _skin(row(u), cos(2 * pi * v)), ROWS, SIDES)
    at = lambda along: LENGTH * (0.5 - along)  # noqa: E731
    _add_fin(mesh, Vec3(0, 0.165, at(0.42)), Vec3(0, 1, 0), 0.24, 0.30, 0.20, 0.020, CAPE)
    for side in (-1, 1):
        _add_fin(mesh, Vec3(side * 0.115, -0.105, at(0.245)), Vec3(side * 0.80, -0.60, 0).normalized(), 0.32, 0.135, 0.20, 0.018, CAPE)
        _add_fin(mesh, Vec3(side * 0.004, 0.012, at(0.920)), Vec3(side, 0, 0), 0.27, 0.150, 0.12, 0.014, CAPE)
        tall, wide, high = _body_at(0.137)
        _add_eye(mesh, Vec3(side * wide * 0.955, high - tall * 0.16, at(0.137)))
    return mesh


def _add_eye(mesh: MeshBuilder, place: Vec3) -> None:
    def point(u: float, v: float) -> Vec3:
        return place + Vec3(cos(pi * u), sin(pi * u) * cos(2 * pi * v), sin(pi * u) * sin(2 * pi * v)) * 0.0135

    _add_grid(mesh, point, lambda u: place, lambda u, v: (0.012, 0.010, 0.010), 8, 12)


class Dolphin(Entity):
    def __init__(self, parent: Entity, mesh, size: float, number: int) -> None:
        super().__init__(parent=parent, shader=dolphin_shader, double_sided=True, scale=size)
        mesh.instanceTo(self)  # all of them have the same body
        self.set_shader_input("shine", 0.45)
        self.set_shader_input("body_length", LENGTH)
        self.size, self.number = size, number
        self.heading, self.pitch, self.roll = 0.0, 0.0, 0.0  # radians
        self.beat = number * 2.0
        self.speed = SPEED
        self.effort = 1.0  # how strongly the tail works
        self.set_shader_input("swim", Vec3(self.beat, 1.0, 0.0))

    def swim_to(self, goal: Vec3) -> None:
        """It cannot stop or turn on the spot, so near the goal it draws curves."""
        way = goal - self.position
        away = hypot(way.x, way.z)
        turn = (atan2(way.x, way.z) - self.heading + pi) % (2 * pi) - pi
        steps = min(time.dt, 0.1)
        turning = clamp(turn * 1.8, -TURNS, TURNS)
        self.heading += turning * steps
        wanted = clamp(away * 1.6, SPEED * 0.75, HURRIES)
        self.speed = lerp(self.speed, wanted, min(steps * 1.5, 1))
        self.pitch = lerp(self.pitch, clamp(way.y / max(away, 1.5), -0.6, 0.6), min(steps * 1.6, 1))
        self.roll = lerp(self.roll, turning * 0.45, min(steps * 2.5, 1))
        flat = cos(self.pitch) * self.speed * steps
        self.position += Vec3(sin(self.heading) * flat, sin(self.pitch) * self.speed * steps, cos(self.heading) * flat)
        self.rotation = Vec3(-degrees(self.pitch), degrees(self.heading), degrees(self.roll))
        # A dolphin beats a few times and then glides.
        glides = 0.5 + 0.5 * sin(self.beat * 0.17 + self.number * 1.9)
        self.effort = lerp(self.effort, 0.30 + 0.70 * max(glides, (self.speed - SPEED) / SPEED), min(steps * 1.5, 1))
        self.beat += 2 * pi * BEATS * (0.55 + 0.45 * self.speed / SPEED) / self.size ** 0.5 * steps
        self.set_shader_input("swim", Vec3(self.beat, self.effort, -turning * 0.20))


class Dolphins(Entity):
    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent)
        mesh, rng = _make_body().build(), random.Random(3)
        self.all = [Dolphin(self, mesh, size, i) for i, size in enumerate(SIZES)]
        self.turned = rng.uniform(0, 2 * pi)
        self.is_placed = False

    def refresh(self, player: tuple[float, float], leads_to: tuple[float, float] | None) -> None:
        """leads_to: where they show the way. None = the player has been there, and they only play."""
        around = WAITS_AROUND if leads_to else PLAYS_AROUND
        self.turned += time.dt * SPEED / around
        x, y = player
        if leads_to:
            way = leads_to[0] - x, leads_to[1] - y
            part = min(LEADS_BY / max(hypot(*way), 0.01), 1)
            x, y = clamp(x + way[0] * part, *LANE), max(y + way[1] * part, NEAREST + WAITS_AROUND * 0.5)
        else:
            y = max(y, NEAREST + PLAYS_AROUND * 0.6)
        goals = []
        for dolphin in self.all:
            angle = self.turned - dolphin.number * (0.55 if leads_to else 0.32) - (0.25 if dolphin.size < 0.8 else 0)
            high = (LOW if leads_to else HIGH) + 0.35 * sin(self.turned * 0.7 + dolphin.number * 2.1) + 0.18 * dolphin.number
            flat = 0.55 if leads_to else 1.0  # the circle is narrow between the columns
            goal = Vec3(x + 0.5 + cos(angle) * around * flat, high, -(y + 0.5) + sin(angle) * around)
            away = hypot(dolphin.x - player[0] - 0.5, -dolphin.z - player[1] - 0.5)
            close = clamp((NEAR_PLAYER[1] - away) / (NEAR_PLAYER[1] - NEAR_PLAYER[0]), 0, 1) if self.is_placed else 0
            goal.y = max(goal.y, high + (OVER_HEADS - high) * close)
            goals.append(goal)
        for dolphin, goal in zip(self.all, goals):
            if not self.is_placed:
                dolphin.position = goal
                dolphin.heading = -self.turned
            dolphin.swim_to(goal)
        self.is_placed = True

    def forget(self) -> None:
        """The next time they are already near the player."""
        self.is_placed = False

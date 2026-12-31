"""How the people of ancient Crete built: columns that are wider at the top, stone horns, walls of blocks and painted plaster."""
import random
from collections.abc import Callable
from math import cos, pi, sin, sqrt

from panda3d.core import Triangulator
from ursina import Entity, Vec3, camera, color

from client.world.campfire import add_fire_light
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_box, add_stick
from client.world.shaders import plain_shader
from client.world.shapes import flat_square, lathe

RED: RgbColor = (0.66, 0.17, 0.11)
DARK_RED: RgbColor = (0.45, 0.11, 0.08)
BLACK: RgbColor = (0.27, 0.25, 0.255)  # any darker, and in the hall its shape is lost
BLUE: RgbColor = (0.20, 0.42, 0.58)
OCHRE: RgbColor = (0.84, 0.60, 0.26)
CREAM: RgbColor = (0.93, 0.87, 0.74)
GYPSUM: RgbColor = (0.95, 0.90, 0.80)
BRONZE: RgbColor = (0.52, 0.36, 0.17)
GOLD: RgbColor = (1.0, 0.72, 0.22)
UP = Vec3(0, 1, 0)
CORNICE = 0.42  # height of the painted edge above every floor
Flat = tuple[float, float]  # a point on a wall: to the right and up


def add_turned(mesh: MeshBuilder, foot: Vec3, outline: list[Flat], tint: RgbColor, sides: int = 24) -> None:
    """Something round. outline: its radius and height, from below up."""
    shape = lathe(outline, sides)
    mesh.add([foot + v for v in shape.vertices], list(shape.normals), [color.rgba(*tint, 1)] * len(shape.vertices), list(shape.triangles))


def make_seal_ring(parent) -> Entity:
    """A golden ring with an oval seal, as big as on a finger."""
    mesh, thick, radius = MeshBuilder(), 0.0022, 0.0105
    around = [(radius + thick * cos(a), thick * sin(a)) for a in (2 * pi * i / 10 for i in range(11))]
    add_turned(mesh, Vec3(0, 0, 0), around, GOLD, 28)
    add_box(mesh, Vec3(radius + 0.002, 0, 0), Vec3(0.004, 0.007, 0.011), GOLD)
    ring = Entity(parent=parent, model=mesh.build(), shader=plain_shader, double_sided=True)
    ring.set_shader_input("shine", 0.9)
    return ring


def add_column(mesh: MeshBuilder, foot: Vec3, height: float, radius: float) -> None:
    """The trunk of a cypress with its thin end down, painted red. radius: at the top."""
    r = radius
    add_turned(mesh, foot, [(r * 1.25, 0), (r * 1.3, 0.03), (r * 1.3, 0.09), (r * 1.2, 0.12), (0, 0.12)], (0.80, 0.77, 0.70))
    top = height - 4.0 * r * 0.55
    add_turned(mesh, foot, [(r * (0.78 + 0.22 * i / 8), 0.11 + (top - 0.11) * i / 8) for i in range(9)], RED)
    ring = 0.16 * r
    for i, tint in enumerate((CREAM, BLUE, CREAM)):
        low = top + ring * i
        add_turned(mesh, foot, [(r, low), (r * 1.08, low + ring * 0.3), (r * 1.08, low + ring * 0.7), (r, low + ring)], tint)
    low = top + 3 * ring
    room = height - low - 0.5 * r
    pillow = [(r * (1.0 + 0.52 * sin(pi * min(i / 10 + 0.08, 1)) ** 0.7), low + room * i / 10) for i in range(11)]
    add_turned(mesh, foot, [(r, low), *pillow[1:], (0, low + room)], BLACK)
    add_box(mesh, foot + Vec3(0, height - 0.25 * r, 0), Vec3(3.0 * r, 0.5 * r, 3.0 * r), BLACK)


def add_horns(mesh: MeshBuilder, middle: Vec3, width: float, height: float, thick: float, along: Vec3, tint: RgbColor = GYPSUM) -> None:
    """The sign of the bull. middle: of its lower edge; along: from one horn to the other."""
    rows, base, across = 18, 0.30, along.cross(UP)
    for side in (-1, 1):
        outer, inner = [], []
        for row in range(rows + 1):
            up = base * row / 4 if row < 4 else base + (1 - base) * ((row - 4) / (rows - 4))
            part = max((up - base) / (1 - base), 0)
            far = 0.46 + 0.10 * up * up
            outer.append(middle + along * side * far * width + UP * up * height)
            inner.append(middle + along * side * min(0.56 * part ** 0.62, far - 0.015) * width + UP * up * height)
        for row in range(rows):
            corners = (outer[row], inner[row], inner[row + 1], outer[row + 1])
            for way in (-1, 1):
                add_quad(mesh, [c + across * way * thick / 2 for c in corners], across * way, tint)
        for line, facing in ((outer, side), (inner, -side)):
            for low, high in zip(line, line[1:]):
                step = high - low
                normal = (step.cross(across) * facing).normalized()
                normal = normal if normal.dot(along) * facing > 0 or normal.y > 0 else -normal
                add_quad(mesh, [low - across * thick / 2, low + across * thick / 2, high + across * thick / 2, high - across * thick / 2], normal, tint)


def add_blocks(
    mesh: MeshBuilder, rng: random.Random, corner: Vec3, along: Vec3, length: float, height: float, normal: Vec3,
    tint: RgbColor = GYPSUM, size: Flat = (1.15, 0.52),
) -> None:
    """A wall of cut stones, as a surface only. corner: its lower left one."""
    add_quad(mesh, [corner, corner + along * length, corner + along * length + UP * height, corner + UP * height], normal, tuple(p * 0.52 for p in tint))
    rows = max(round(height / size[1]), 1)
    tall = height / rows
    for row in range(rows):
        at, low = -size[0] * (0.5 if row % 2 else 0) * rng.uniform(0.8, 1.1), row * tall
        while at < length - 0.02:
            end = at + size[0] * rng.uniform(0.75, 1.3)
            left, right = max(at, 0) + 0.014, min(end, length) - 0.014
            at = end
            if right - left < 0.05:
                continue
            shade = rng.uniform(0.86, 1.06)
            lean = (normal + along * rng.uniform(-0.05, 0.05) + UP * rng.uniform(-0.05, 0.05)).normalized()
            out = corner + normal * 0.012
            corners = [out + along * x + UP * y for x, y in ((left, low + 0.012), (right, low + 0.012), (right, low + tall - 0.012), (left, low + tall - 0.012))]
            add_quad(mesh, corners, lean, tuple(part * shade for part in tint))


def add_paving(
    mesh: MeshBuilder, rng: random.Random, area: tuple[float, float, float, float], height: Callable[[float], float],
    tint: RgbColor, size: Flat = (1.3, 1.0), gap: float = 0.025,
) -> None:
    """Flat stones side by side. area: x, y, width and length on the map; height(y): of the ground."""
    x, y, width, length = area
    rows = max(round(length / size[1]), 1)
    for row in range(rows):
        far, near = y + length * row / rows + gap, y + length * (row + 1) / rows - gap
        at = 0.0
        while at < width - 0.02:
            wide = size[0] * rng.uniform(0.7, 1.3)
            if width - at - wide < size[0] * 0.45:
                wide = width - at
            shade = rng.uniform(0.82, 1.08)
            left, right = x + at + gap, x + at + wide - gap
            at += wide
            slope = (height(far) - height(near)) / (near - far)
            normal = Vec3(rng.uniform(-0.03, 0.03), 1, -slope).normalized()
            corners = [Vec3(px, height(py) + 0.012, -py) for px, py in ((left, near), (right, near), (right, far), (left, far))]
            add_quad(mesh, corners, normal, tuple(part * shade for part in tint))


def add_brazier(parent: Entity, place: Vec3, height: float = 1.0) -> None:
    """A bronze bowl with fire, on three legs."""
    metal = MeshBuilder()
    bowl = [(0.05, height - 0.20), (0.20, height - 0.16), (0.32, height - 0.05), (0.37, height + 0.04), (0.39, height + 0.05), (0.35, height + 0.03), (0.0, height - 0.03)]
    add_turned(metal, Vec3(0, 0, 0), bowl, BRONZE, 28)
    for i in range(3):
        angle = 2 * pi * i / 3 + 0.4
        way = Vec3(cos(angle), 0, sin(angle))
        add_stick(metal, [way * 0.34, way * 0.22 + UP * height * 0.55, way * 0.27 + UP * (height - 0.09)], [0.035, 0.022, 0.03], BRONZE, 8)
    stand = Entity(parent=parent, position=place)
    Entity(parent=stand, model=metal.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.45)
    for aside, size in ((-0.09, 0.50), (0.10, 0.62), (0.0, 0.42)):
        add_fire_light(stand, flat_square(size, size * 1.3), glow=0, position=(aside, height - 0.03, -aside), rotation_y=camera.rotation_y)
    add_fire_light(stand, flat_square(2.6, 2.6), glow=1, position=(0, 0.035, -1.3), rotation_x=90)


class Painting:
    """Pictures on a wall. They are put together from flat pieces of one color, each one a hair in front of the last."""

    def __init__(self, mesh: MeshBuilder, corner: Vec3, along: Vec3, normal: Vec3) -> None:
        """corner: where the point (0, 0) of the wall is."""
        self.mesh, self.corner, self.along, self.normal = mesh, corner, along, normal
        self.layer = 0.016

    def move(self, right: float, up: float = 0.0, is_mirrored: bool = False) -> "Painting":
        """The same wall, but (0, 0) is somewhere else on it."""
        other = Painting(self.mesh, self.corner + self.along * right + UP * up, self.along * (-1 if is_mirrored else 1), self.normal)
        other.layer = self.layer
        return other

    def next_layer(self) -> None:
        self.layer += 0.0025

    def _at(self, point: Flat) -> Vec3:
        return self.corner + self.along * point[0] + UP * point[1] + self.normal * self.layer

    def shape(self, points: list[Flat], tint: RgbColor) -> None:
        cutter = Triangulator()
        for x, y in points:
            cutter.addPolygonVertex(cutter.addVertex(x, y))
        cutter.triangulate()
        triangles = []
        for i in range(cutter.getNumTriangles()):
            triangles += [cutter.getTriangleV0(i), cutter.getTriangleV1(i), cutter.getTriangleV2(i)]
        self.mesh.add([self._at(p) for p in points], [self.normal] * len(points), [color.rgba(*tint, 1)] * len(points), triangles)

    def band(self, left: float, right: float, low: float, high: float, tint: RgbColor) -> None:
        self.shape([(left, low), (right, low), (right, high), (left, high)], tint)

    def oval(self, middle: Flat, width: float, height: float, tint: RgbColor, sides: int = 24) -> None:
        self.shape([(middle[0] + cos(2 * pi * i / sides) * width / 2, middle[1] + sin(2 * pi * i / sides) * height / 2) for i in range(sides)], tint)

    def line(self, points: list[Flat], thick: float | list[float], tint: RgbColor) -> None:
        """thick: everywhere, or at every point."""
        vertices, triangles = [], []
        for i, (x, y) in enumerate(points):
            (ax, ay), (bx, by) = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
            length = sqrt((bx - ax) ** 2 + (by - ay) ** 2) or 1
            half = (thick[i] if isinstance(thick, list) else thick) / 2
            nx, ny = -(by - ay) / length * half, (bx - ax) / length * half
            vertices += [self._at((x + nx, y + ny)), self._at((x - nx, y - ny))]
            if i:
                a = 2 * i - 2
                triangles += [a, a + 1, a + 2, a + 1, a + 3, a + 2]
        self.mesh.add(vertices, [self.normal] * len(vertices), [color.rgba(*tint, 1)] * len(vertices), triangles)


def smooth_line(points: list[Flat], is_closed: bool = False, steps: int = 6) -> list[Flat]:
    """The same line without corners."""
    count, line = len(points), []
    for i in range(count if is_closed else count - 1):
        a, b, c, d = (
            points[j % count] if is_closed else points[min(max(j, 0), count - 1)] for j in (i - 1, i, i + 1, i + 2)
        )
        for step in range(steps):
            t = step / steps
            line.append(tuple(
                0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                for p, q, r, s in zip(a, b, c, d)
            ))
    return line if is_closed else [*line, points[-1]]


def paint_spirals(wall: Painting, left: float, right: float, middle: float, size: float, tint: RgbColor) -> None:
    """A row of running spirals, each one flowing into the next."""
    count = max(round((right - left) / (size * 1.25)), 1)
    apart = (right - left) / count
    for i in range(count):
        x = left + apart * (i + 0.5)
        turns = [(x - cos(a) * size / 2 * (1 - a / 15), middle + sin(a) * size / 2 * (1 - a / 15)) for a in (12.5 * j / 40 for j in range(41))]
        wall.line(turns, size * 0.10, tint)
        wall.line(smooth_line([(x - size / 2, middle), (x - size * 0.52, middle - size * 0.3), (x - apart * 0.5, middle - size * 0.52), (x - apart + size * 0.3, middle - size * 0.40)]), size * 0.10, tint)
        wall.oval((x, middle), size * 0.16, size * 0.16, OCHRE, 12)


def paint_shield(wall: Painting, x: float, low: float, height: float, hide: RgbColor, rng: random.Random) -> None:
    """The big shields of that time had the shape of the number eight and were covered with the skin of a cow."""
    def outline(size: float) -> list[Flat]:
        points = []
        for i in range(40):
            a = 2 * pi * i / 40
            wide = 0.36 * (abs(cos(a)) ** 0.8) * (0.70 + 0.30 * min(abs(sin(a)) / 0.35, 1))
            points.append((x + (1 if cos(a) > 0 else -1) * wide * height * size, low + height * (0.5 + 0.5 * sin(a) * size)))
        return points

    wall.shape(outline(1.0), OCHRE)
    wall.next_layer()
    wall.shape(outline(0.91), hide)
    wall.next_layer()
    for _ in range(9):
        side, up = rng.uniform(-0.16, 0.16) * height, rng.choice((0.25, 0.75)) + rng.uniform(-0.13, 0.13)
        size = rng.uniform(0.05, 0.11) * height
        wall.oval((x + side, low + up * height), size, size * rng.uniform(0.9, 1.5), DARK_RED if hide == CREAM else CREAM, 9)
    wall.line([(x, low + 0.12 * height), (x, low + 0.88 * height)], 0.035 * height, OCHRE)
    wall.next_layer()


def paint_griffin(wall: Painting) -> None:
    """It lies and looks to the right: the body of a lion, the head of an eagle and feathers of a peacock. About 2.4 long, 1.5 high."""
    skin, dark = (0.95, 0.88, 0.70), (0.30, 0.13, 0.09)
    tail = smooth_line([(0.22, 0.30), (-0.02, 0.42), (-0.10, 0.70), (0.02, 0.95), (0.16, 0.92), (0.15, 0.80)])
    body = smooth_line([
        (0.10, 0.05), (0.10, 0.34), (0.32, 0.56), (0.70, 0.58), (1.10, 0.56), (1.38, 0.72), (1.52, 0.98), (1.60, 1.22), (1.78, 1.34),
        (1.96, 1.28), (2.04, 1.16), (1.92, 1.12), (1.84, 1.00), (1.80, 0.74), (1.74, 0.44), (1.70, 0.20), (2.10, 0.15), (2.32, 0.12),
        (2.34, 0.02), (1.95, 0.0), (1.48, 0.02), (1.32, 0.22), (1.02, 0.24), (0.86, 0.14), (1.14, 0.10), (1.18, 0.01), (0.70, 0.0), (0.30, 0.0),
    ], is_closed=True)
    wall.line(tail, 0.075, dark)
    wall.line([*body, body[0]], 0.055, dark)
    wall.next_layer()
    wall.line(tail, 0.045, skin)
    wall.shape(body, skin)
    wall.next_layer()
    wall.line(smooth_line([(0.44, 0.10), (0.72, 0.26), (0.70, 0.46), (0.50, 0.52)]), 0.022, dark)  # the thigh
    wall.line(smooth_line([(1.50, 0.10), (1.42, 0.36), (1.50, 0.58)]), 0.022, dark)
    for i in range(5):  # curls on the shoulder
        x, y = 1.50 + 0.045 * i, 0.46 + 0.13 * i
        wall.line([(x + cos(a) * (0.085 - a * 0.010), y + sin(a) * (0.085 - a * 0.010)) for a in (0.5 * j for j in range(15))], 0.018, BLUE if i % 2 else RED)
    wall.shape(smooth_line([(1.93, 1.29), (2.08, 1.20), (2.10, 1.06), (2.00, 1.12), (1.90, 1.14)], is_closed=True), OCHRE)  # the beak
    wall.next_layer()
    wall.oval((1.82, 1.22), 0.075, 0.06, dark, 12)
    for i, (reach, bend) in enumerate(((0.42, 0.10), (0.50, 0.02), (0.50, -0.10), (0.42, -0.20))):  # the crest
        root = (1.74 - 0.05 * i, 1.32 - 0.05 * i)
        end = (root[0] - reach * 0.75, root[1] + reach * 0.62 + bend)
        wall.line(smooth_line([root, ((root[0] + end[0]) / 2 - 0.02, (root[1] + end[1]) / 2 + 0.05), end]), 0.032, BLUE)
        wall.oval(end, 0.10, 0.10, BLUE, 14)
        wall.next_layer()
        wall.oval(end, 0.05, 0.05, OCHRE, 10)
    wall.line(smooth_line([(1.44, 0.80), (1.58, 0.72), (1.76, 0.74)]), 0.05, BLUE)  # a necklace
    wall.next_layer()


def paint_papyrus(wall: Painting, x: float, height: float, lean: float) -> None:
    """A tall flower like a fan."""
    stem, flower = (0.33, 0.44, 0.36), (0.40, 0.55, 0.50)
    top = (x + lean, height)
    wall.line(smooth_line([(x, 0), (x + lean * 0.3, height * 0.5), top]), [0.045] * 6 + [0.030] * 7, stem)
    fan = [top, *((top[0] + sin(a) * 0.20, top[1] + cos(a) * 0.17) for a in (-1.15 + 2.3 * i / 10 for i in range(11)))]
    wall.shape(fan, flower)
    wall.next_layer()
    for i in range(6):
        a = -1.0 + 2.0 * i / 5
        wall.line([(top[0] + sin(a) * 0.05, top[1] + cos(a) * 0.04), (top[0] + sin(a) * 0.20, top[1] + cos(a) * 0.17)], 0.014, RED)


def add_quad(mesh: MeshBuilder, corners: list[Vec3], normal: Vec3, tint: RgbColor) -> None:
    mesh.add(corners, [normal] * 4, [color.rgba(*tint, 1)] * 4, [0, 1, 2, 0, 2, 3])


def long_size(along: Vec3, length: float, height: float, thick: float) -> Vec3:
    """Of a box that lies along a wall."""
    return Vec3(length, height, thick) if along.x else Vec3(thick, height, length)


def add_cornice(paint: MeshBuilder, corner: Vec3, along: Vec3, length: float, normal: Vec3) -> None:
    """The ends of round beams between two painted boards."""
    middle = corner + along * length / 2
    add_box(paint, middle + UP * CORNICE / 2, long_size(along, length + 0.10, CORNICE, 0.12), CREAM)
    for up, tint in ((0.045, RED), (CORNICE - 0.045, BLUE)):
        add_box(paint, middle + UP * up, long_size(along, length + 0.20, 0.09, 0.24), tint)
    wall = Painting(paint, corner + normal * 0.05, along, normal)
    count = round(length / 0.36)
    for i in range(count):
        x = length * (i + 0.5) / count
        wall.oval((x, CORNICE / 2), 0.23, 0.23, BLACK, 14)
    wall.next_layer()
    for i in range(count):
        wall.oval((length * (i + 0.5) / count, CORNICE / 2), 0.16, 0.16, BLUE if i % 2 else OCHRE, 12)


def add_window(paint: MeshBuilder, sill: Vec3, along: Vec3, normal: Vec3, height: float) -> None:
    """sill: the middle of its lower edge."""
    wide = 0.95
    dark = [sill + along * side * wide / 2 + UP * up + normal * 0.02 for side, up in ((-1, 0), (1, 0), (1, height), (-1, height))]
    add_quad(paint, dark, normal, (0.16, 0.11, 0.10))
    for side in (-0.5, 0, 0.5):
        add_box(paint, sill + along * side * wide + UP * height / 2, long_size(along, 0.11 if side else 0.07, height + 0.12, 0.14), RED)
    for up in (0, height * 0.55, height):
        add_box(paint, sill + UP * up, long_size(along, wide + 0.12, 0.10 if up in (0, height) else 0.07, 0.15), RED)

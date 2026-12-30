"""The palace of Poseidon at the bottom of the sea: pale stone, gold, shells and pearls.

Homer says only that it is golden, that it gleams and that it never decays. How it looks is our own idea.
"""
import random
from functools import partial
from math import cos, pi, sin

from ursina import Entity, Vec3, camera, color

from client.world.corals import add_scallop
from client.world.light_shafts import add_to_picture
from client.world.meshes import MeshBuilder
from client.world.minoan import UP, Painting, add_blocks, add_paving, add_quad, add_turned, paint_spirals, smooth_line
from client.world.pieces import RgbColor, add_box, add_stick
from client.world.shaders import column_shader, glow_shader, plain_shader, stone_shader
from client.world.shapes import ball, flat_square
from shared.seabed import (
    MIDDLE, PALACE_FRONT, PEARLS, PLATFORM, PLATFORM_HALF_WIDTH, PORCH_COLUMNS, ROAD_COLUMNS, STEPS_FROM, STEPS_TO,
)
from shared.world import Tile

MARBLE: RgbColor = (0.90, 0.93, 0.88)
GOLD: RgbColor = (1.0, 0.62, 0.20)  # redder than on land, because the water swallows red
NACRE: RgbColor = (0.95, 0.88, 0.86)  # mother-of-pearl
SEA_BLUE: RgbColor = (0.10, 0.34, 0.46)
DEEP: RgbColor = (0.05, 0.16, 0.24)
ALONG_X, TO_FRONT = Vec3(1, 0, 0), Vec3(0, 0, -1)

GATE_HALF_WIDTH, GATE_SPRING, GATE_TOP = 1.75, 2.5, 4.15  # above the platform
PORTAL_HALF_WIDTH, PORTAL_HEIGHT = 4.2, 6.2  # the part of the front around the gate, a little nearer than the rest
PORTAL_FRONT = PALACE_FRONT - 0.05
WING_FRONT = PALACE_FRONT - 0.7
WINGS = (  # from where to where, seen from the middle of the palace; how high; and where their floor is
    (-12.0, -PORTAL_HALF_WIDTH, 4.7, PLATFORM), (PORTAL_HALF_WIDTH, 12.0, 4.7, PLATFORM), (-19.0, -12.0, 3.5, 0.0), (12.0, 19.0, 3.5, 0.0),
)
NICHES = 3  # in every wing
STEPS = 4
TOWERS = ((-8.2, 5.5, 1.55, 8.6), (8.2, 5.5, 1.55, 8.6), (-15.5, 6.5, 1.25, 6.4), (15.5, 6.5, 1.25, 6.4))  # from the middle, y, radius, height
GREAT_TOWER = (4.6, 3.3, 7.6)  # y, radius, and how high its roof begins
ROAD_HALF_WIDTH, ROAD_TO = 2.6, 35.0


def _at(aside: float, up: float, y: float) -> Vec3:
    """aside: from the middle of the palace."""
    return Vec3(MIDDLE + aside, up, -y)


class SeaPalace:
    """Adds itself to the sea bottom in a few steps."""

    def __init__(self, parent: Entity) -> None:
        self.parent = parent
        self.random = random.Random(55)
        self.steps = [
            self._add_platform, self._add_road, *(partial(self._add_wing, *wing) for wing in WINGS), self._add_portal, self._add_gate, self._add_towers, self._add_great_tower, partial(self._add_columns, PORCH_COLUMNS, PLATFORM, 4.3, 0.33), partial(self._add_columns, ROAD_COLUMNS, 0.0, 3.5, 0.29), self._add_pearls,
        ]

    def _show(self, stone: MeshBuilder | None = None, paint: MeshBuilder | None = None, gold: MeshBuilder | None = None, columns: MeshBuilder | None = None) -> None:
        for mesh, shader, shine in ((stone, stone_shader, 0), (paint, plain_shader, 0.10), (gold, plain_shader, 0.75), (columns, column_shader, 0.35)):
            if mesh and mesh.vertices:
                part = Entity(parent=self.parent, model=mesh.build(), shader=shader, double_sided=True)
                if shine:
                    part.set_shader_input("shine", shine)

    def _add_platform(self) -> None:
        rng, stone, gold = self.random, MeshBuilder(), MeshBuilder()
        half = PLATFORM_HALF_WIDTH
        add_quad(stone, [_at(-half, PLATFORM - 0.01, STEPS_TO), _at(half, PLATFORM - 0.01, STEPS_TO), _at(half, PLATFORM - 0.01, WING_FRONT), _at(-half, PLATFORM - 0.01, WING_FRONT)], UP, tuple(p * 0.6 for p in MARBLE))
        add_paving(stone, rng, (MIDDLE - half, WING_FRONT, 2 * half, STEPS_TO - WING_FRONT), lambda y: PLATFORM - 0.005, MARBLE, size=(1.4, 1.15), gap=0.016)
        deep, rise = (STEPS_FROM - STEPS_TO) / STEPS, PLATFORM / STEPS
        for i in range(STEPS):
            near = STEPS_FROM - i * deep
            top = rise * (i + 1) - 0.02
            at = -half
            while at < half - 0.01:  # every step is laid of long stones
                end = min(at + rng.uniform(1.7, 2.6), half)
                shade = rng.uniform(0.88, 1.05)
                add_box(stone, _at((at + end) / 2, top / 2, near - deep / 2 - 0.02), Vec3(end - at - 0.02, top, deep + 0.04), tuple(p * shade for p in MARBLE))
                at = end
        for side in (-1, 1):  # low walls beside the steps
            add_box(stone, _at(side * (half + 0.45), (PLATFORM + 0.5) / 2, (STEPS_FROM + WING_FRONT) / 2 + 0.2), Vec3(0.9, PLATFORM + 0.5, STEPS_FROM - WING_FRONT + 0.4), MARBLE)
            add_box(gold, _at(side * (half + 0.45), PLATFORM + 0.53, (STEPS_FROM + WING_FRONT) / 2 + 0.2), Vec3(1.0, 0.09, STEPS_FROM - WING_FRONT + 0.5), GOLD)
            add_scallop(gold, _at(side * (half + 0.45), PLATFORM + 0.55, STEPS_FROM - 0.1), ALONG_X, UP, 0.95, GOLD)
        self._show(stone, gold=gold)

    def _add_road(self) -> None:
        """Big flat stones, half covered by the sand."""
        rng, stone = self.random, MeshBuilder()
        y = STEPS_FROM + 0.05
        while y < ROAD_TO:
            deep, x = rng.uniform(0.8, 1.2), -ROAD_HALF_WIDTH
            fades = max((y - ROAD_TO + 7) / 7, 0)
            while x < ROAD_HALF_WIDTH - 0.1:
                wide = min(rng.uniform(0.9, 1.6), ROAD_HALF_WIDTH - x)
                if ROAD_HALF_WIDTH - x - wide < 0.5:
                    wide = ROAD_HALF_WIDTH - x
                if rng.random() > 0.10 + 0.75 * fades:
                    corners = [(x, y + deep), (x + wide, y + deep), (x + wide, y), (x, y)]
                    middle = (x + wide / 2, y + deep / 2)
                    corners = [_at(middle[0] + (a - middle[0]) * rng.uniform(0.90, 0.97), 0.014, middle[1] + (b - middle[1]) * rng.uniform(0.90, 0.97)) for a, b in corners]
                    shade = rng.uniform(0.70, 0.95)
                    add_quad(stone, corners, Vec3(rng.uniform(-0.04, 0.04), 1, rng.uniform(-0.04, 0.04)).normalized(), tuple(p * shade for p in MARBLE))
                x += wide
            y += deep
        self._show(stone)

    # --- The front ---

    def _add_wing(self, left: float, right: float, height: float, foot: float) -> None:
        rng, stone, paint, gold = self.random, MeshBuilder(), MeshBuilder(), MeshBuilder()
        length, top = right - left, PLATFORM + height
        add_blocks(stone, rng, _at(left, 0, WING_FRONT), ALONG_X, length, top, TO_FRONT, MARBLE, size=(1.3, 0.62))
        add_blocks(stone, rng, _at(right, 0, WING_FRONT), Vec3(0, 0, 1), 8.0, top, ALONG_X, MARBLE, size=(1.3, 0.62))
        add_quad(stone, [_at(left, top, WING_FRONT), _at(right, top, WING_FRONT), _at(right, top, WING_FRONT - 8), _at(left, top, WING_FRONT - 8)], UP, MARBLE)
        wall = Painting(paint, _at(left, foot, WING_FRONT), ALONG_X, TO_FRONT)
        tall, apart = height + PLATFORM - foot, length / NICHES
        wall.band(0, length, tall - 0.95, tall - 0.30, SEA_BLUE)
        for i in range(NICHES):
            middle = apart * (i + 0.5)
            arch = [(middle + cos(a) * 0.72, 2.25 + sin(a) * 0.80) for a in (pi * j / 14 for j in range(15))]
            wall.shape([(middle + 0.72, 0.55), *arch, (middle - 0.72, 0.55)], DEEP)
        wall.next_layer()
        paint_spirals(wall, 0.15, length - 0.15, tall - 0.62, 0.42, (0.80, 0.70, 0.42))
        for i in range(NICHES):  # a shell in every niche, and a half of a column at each side of it
            middle = left + apart * (i + 0.5)
            add_scallop(gold, _at(middle, foot + 2.02, WING_FRONT + 0.10), ALONG_X, UP, 0.98, NACRE if i % 2 else GOLD, bulge=0.16)
            add_box(stone, _at(middle, foot + 0.48, WING_FRONT + 0.14), Vec3(1.75, 0.14, 0.32), MARBLE)
        for i in range(NICHES + 1):
            x = min(max(left + apart * i, left + 0.26), right - 0.26)
            add_turned(stone, _at(x, foot, WING_FRONT), [(0.30, 0), (0.30, 0.16), (0.23, 0.24), (0.20, tall - 1.35), (0.21, tall - 1.32)], MARBLE, 16)
            add_turned(gold, _at(x, foot, WING_FRONT), [(0.20, tall - 1.36), (0.25, tall - 1.28), (0.34, tall - 1.02), (0.34, tall - 0.95), (0, tall - 0.95)], GOLD, 16)
        for up, thick, out in ((top - 0.14, 0.28, 0.24), (top - 0.98, 0.10, 0.12)):
            add_box(gold, _at((left + right) / 2, up, WING_FRONT + out / 2 - 0.02), Vec3(length + 0.10, thick, out), GOLD)
            add_box(gold, _at(right + out / 2 - 0.02, up, WING_FRONT - 4), Vec3(out, thick, 8.0), GOLD)
        for i in range(int(length / 1.1)):  # small shells along the edge of the roof
            add_scallop(gold, _at(left + length * (i + 0.5) / int(length / 1.1), top - 0.02, WING_FRONT + 0.08), ALONG_X, UP, 0.52, GOLD, ribs=6, detail=3)
        self._show(stone, paint, gold)

    def _add_portal(self) -> None:
        """The high part around the gate, under the biggest shell of all."""
        rng, stone, paint, gold = self.random, MeshBuilder(), MeshBuilder(), MeshBuilder()
        half, top = PORTAL_HALF_WIDTH, PLATFORM + PORTAL_HEIGHT
        arch = [(cos(a) * GATE_HALF_WIDTH, GATE_SPRING + sin(a) * (GATE_TOP - GATE_SPRING)) for a in (pi * i / 24 for i in range(25))]
        front = Painting(stone, _at(0, PLATFORM, PORTAL_FRONT), ALONG_X, TO_FRONT)
        front.layer = 0
        for side in (-1, 1):  # the wall has a hole, so it is made of two halves
            edge = [(x, y) for x, y in arch if x * side >= -1e-6]
            edge = edge if side > 0 else edge[::-1]
            front.shape([(side * GATE_HALF_WIDTH, 0), *edge, (0, PORTAL_HEIGHT), (side * half, PORTAL_HEIGHT), (side * half, 0)], MARBLE)
            add_blocks(stone, rng, _at(side * (GATE_HALF_WIDTH + 1.05) - 0.72, PLATFORM, PORTAL_FRONT + 0.05), ALONG_X, 1.44, GATE_TOP, TO_FRONT, MARBLE, size=(0.9, 0.55))
        add_quad(stone, [_at(half, PLATFORM, PORTAL_FRONT), _at(half, PLATFORM, WING_FRONT - 4), _at(half, top, WING_FRONT - 4), _at(half, top, PORTAL_FRONT)], ALONG_X, MARBLE)
        add_quad(stone, [_at(-half, top, PORTAL_FRONT), _at(half, top, PORTAL_FRONT), _at(half, top, WING_FRONT - 4), _at(-half, top, WING_FRONT - 4)], UP, MARBLE)
        trim = Painting(gold, _at(0, PLATFORM, PORTAL_FRONT), ALONG_X, TO_FRONT)
        trim.layer = 0.03
        outer = [(x * 1.10, y + 0.12 * max(y - GATE_SPRING, 0)) for x, y in arch]
        trim.line([(GATE_HALF_WIDTH * 1.10, 0), *outer, (-GATE_HALF_WIDTH * 1.10, 0)], 0.30, GOLD)
        wall = Painting(paint, _at(0, PLATFORM, PORTAL_FRONT), ALONG_X, TO_FRONT)
        wall.band(-half, half, PORTAL_HEIGHT - 1.10, PORTAL_HEIGHT - 0.32, SEA_BLUE)
        wall.next_layer()
        paint_spirals(wall, -half + 0.1, half - 0.1, PORTAL_HEIGHT - 0.71, 0.52, (0.86, 0.72, 0.36))
        for up, thick, out in ((top - 0.16, 0.34, 0.42), (top - 1.14, 0.12, 0.18)):
            add_box(gold, _at(0, up, PORTAL_FRONT + out / 2 - 0.02), Vec3(2 * half + 0.24, thick, out), GOLD)
            add_box(gold, _at(half + 0.05, up, (PORTAL_FRONT + WING_FRONT - 4) / 2), Vec3(out, thick, PORTAL_FRONT - WING_FRONT + 4), GOLD)
        for side in (-1, 1):
            x, tall = side * (half - 0.42), PORTAL_HEIGHT - 1.2
            add_turned(stone, _at(x, PLATFORM, PORTAL_FRONT + 0.12), [(0.46, 0), (0.46, 0.2), (0.36, 0.32), (0.31, tall - 0.62)], MARBLE, 20)
            add_turned(gold, _at(x, PLATFORM, PORTAL_FRONT + 0.12), [(0.31, tall - 0.64), (0.38, tall - 0.5), (0.52, tall - 0.1), (0.52, tall), (0, tall)], GOLD, 20)
            self._add_trident(gold, _at(side * (half - 0.25), top, PORTAL_FRONT + 0.05), 2.3)
        add_scallop(gold, _at(0, top - 0.05, PORTAL_FRONT + 0.05), ALONG_X, UP, 3.1, GOLD, bulge=0.20, ribs=11, detail=8)
        self._show(stone, paint, gold)
        pearl = Entity(parent=self.parent, model=ball(24), position=_at(0, top + 0.45, PORTAL_FRONT + 0.75), scale=0.85, color=color.rgba(0.96, 0.93, 0.90, 1), shader=plain_shader)
        pearl.set_shader_input("shine", 0.8)

    @staticmethod
    def _add_trident(gold: MeshBuilder, foot: Vec3, height: float) -> None:
        fork = height * 0.62
        add_stick(gold, [foot, foot + UP * height * 0.97], [height * 0.022] * 2, GOLD, 8)
        for side in (-1, 1):
            curve = [Vec3(side * a * height, fork + b * height, 0) for a, b in ((0, 0), (0.09, 0.02), (0.125, 0.08), (0.12, 0.30))]
            add_stick(gold, [foot + p for p in curve], [height * r for r in (0.020, 0.020, 0.018, 0.014)], GOLD, 8)
        for aside, up in ((-0.12, 0.88), (0, 0.95), (0.12, 0.88)):  # their points
            tip = foot + Vec3(aside * height, up * height, 0)
            add_stick(gold, [tip, tip + UP * height * 0.05, tip + UP * height * 0.15], [height * 0.014, height * 0.036, 0.002], GOLD, 6)

    def _add_gate(self) -> None:
        """Behind it is a long dark hall."""
        inside, gold = MeshBuilder(), MeshBuilder()
        half, near, far = GATE_HALF_WIDTH + 0.02, PORTAL_FRONT, PORTAL_FRONT - 7.0
        light, middle, black = (0.16, 0.30, 0.33), (0.025, 0.075, 0.10), (0.004, 0.014, 0.022)
        arch = [(half, 0.0), *((cos(a) * half, GATE_SPRING + sin(a) * (GATE_TOP - GATE_SPRING)) for a in (pi * i / 16 for i in range(17))), (-half, 0.0), (half, 0.0)]
        for (start, first), (end, last) in (((near, light), (near - 1.6, middle)), ((near - 1.6, middle), (far, black))):
            for (ax, ay), (bx, by) in zip(arch, arch[1:]):
                corners = [_at(ax, PLATFORM + ay, start), _at(bx, PLATFORM + by, start), _at(bx, PLATFORM + by, end), _at(ax, PLATFORM + ay, end)]
                inside.add(corners, [UP] * 4, [color.rgba(*first, 1)] * 2 + [color.rgba(*last, 1)] * 2, [0, 1, 2, 0, 2, 3])
        back = [_at(-half, PLATFORM, far), _at(half, PLATFORM, far), _at(half, PLATFORM + GATE_TOP, far), _at(-half, PLATFORM + GATE_TOP, far)]
        inside.add(back, [TO_FRONT] * 4, [color.rgba(*black, 1)] * 4, [0, 1, 2, 0, 2, 3])
        Entity(parent=self.parent, model=inside.build(), double_sided=True)
        add_box(gold, _at(0, PLATFORM + 0.02, near + 0.05), Vec3(2 * GATE_HALF_WIDTH, 0.05, 0.26), GOLD)
        self._show(gold=gold)

    # --- What rises behind the front ---

    def _add_towers(self) -> None:
        """Their roofs are twisted like the shell of a sea snail."""
        stone, paint, gold = MeshBuilder(), MeshBuilder(), MeshBuilder()
        for aside, y, radius, height in TOWERS:
            foot = _at(aside, 0, y)
            add_turned(stone, foot, [(radius * 1.05, 0), (radius, height * 0.5), (radius, height - 0.9), (radius * 1.10, height - 0.7), (radius * 1.10, height)], MARBLE, 32)
            add_turned(gold, foot, [(radius * 1.12, height - 0.12), (radius * 1.22, height), (radius * 1.22, height + 0.14), (radius, height + 0.14)], GOLD, 32)
            add_turned(paint, foot, [(radius * 1.015, height - 1.75), (radius * 1.015, height - 1.05)], SEA_BLUE, 32)
            for i in range(10):
                angle = 2 * pi * i / 10
                way = Vec3(cos(angle), 0, sin(angle))
                add_stick(gold, [foot + way * radius * 1.03 + UP * (height - 1.7), foot + way * radius * 1.03 + UP * (height - 1.1)], [0.05, 0.05], GOLD, 6)
            self._add_snail_roof(gold, foot + UP * (height + 0.1), radius * 1.06, radius * 2.6)
        self._show(stone, paint, gold)

    @staticmethod
    def _add_snail_roof(mesh: MeshBuilder, foot: Vec3, radius: float, height: float) -> None:
        sides, rows, turns = 40, 48, 5.0
        vertices, normals, triangles = [], [], []

        def point(row: float, side: float) -> Vec3:
            up, angle = row / rows, 2 * pi * side / sides
            swollen = abs(sin(pi * (up * turns + side / sides))) ** 0.6
            wide = radius * (1 - up) ** 0.95 * (0.80 + 0.24 * swollen)
            return foot + Vec3(cos(angle) * wide, height * (1 - (1 - up) ** 1.25), sin(angle) * wide)

        for row in range(rows + 1):
            for side in range(sides + 1):
                vertices.append(point(row, side))
                normal = (point(row, side + 0.5) - point(row, side - 0.5)).cross(point(min(row + 0.5, rows), side) - point(max(row - 0.5, 0), side))
                angle = 2 * pi * side / sides
                outward = Vec3(cos(angle), 0.4, sin(angle))
                normal = normal.normalized() if normal.length() else UP
                normals.append(normal if normal.dot(outward) > 0 else -normal)
        for row in range(rows):
            for side in range(sides):
                a = row * (sides + 1) + side
                triangles += [a, a + sides + 1, a + 1, a + 1, a + sides + 1, a + sides + 2]
        mesh.add(vertices, normals, [color.rgba(*GOLD, 1)] * len(vertices), triangles)

    def _add_great_tower(self) -> None:
        stone, gold = MeshBuilder(), MeshBuilder()
        y, radius, low = GREAT_TOWER
        foot = _at(0, 0, y)
        add_turned(stone, foot, [(radius * 0.98, 0), (radius * 0.98, low - 0.4), (radius * 1.06, low - 0.2), (radius * 1.06, low)], MARBLE, 40)
        add_turned(gold, foot, [(radius * 1.08, low - 0.16), (radius * 1.12, low), (radius * 1.12, low + 0.14), (radius, low + 0.14)], GOLD, 40)
        self._add_snail_roof(gold, foot + UP * (low + 0.1), radius * 1.02, radius * 2.3)
        self._show(stone, gold=gold)

    # --- Before it ---

    def _add_columns(self, tiles: tuple[Tile, ...], foot: float, height: float, radius: float) -> None:
        """They carry no roof: there is no rain here. A shell lies on the top of each."""
        columns = MeshBuilder()
        for x, y in tiles:
            place = Vec3(x + 0.5, foot, -(y + 0.5))
            add_box(columns, place + UP * 0.09, Vec3(radius * 3.0, 0.18, radius * 3.0), MARBLE)
            add_turned(columns, place, [(radius * 1.35, 0.18), (radius * 1.42, 0.25), (radius * 1.35, 0.33), (radius * 1.08, 0.38)], GOLD, 24)
            self._add_twisted_shaft(columns, place, radius, 0.36, height - 0.55)
            add_turned(columns, place, [(radius * r, height - h) for r, h in ((0.86, 0.60), (1.0, 0.52), (0.94, 0.46), (1.15, 0.34), (1.55, 0.10), (1.60, 0.0), (0, 0.0))], GOLD, 24)
            for angle in (0, pi / 2, pi, 3 * pi / 2):
                right = Vec3(cos(angle), 0, sin(angle))
                add_scallop(columns, place + UP * height + right.cross(UP) * 0.05, right, UP, radius * 1.75, NACRE, bulge=0.24, ribs=5, detail=3)
        self._show(columns=columns)

    @staticmethod
    def _add_twisted_shaft(mesh: MeshBuilder, place: Vec3, radius: float, low: float, high: float) -> None:
        """Its grooves turn around it, as on some seashells."""
        sides, rows, grooves = 40, 26, 8
        vertices, normals, colors, triangles = [], [], [], []
        for row in range(rows + 1):
            up = row / rows
            wide = radius * (1.0 - 0.14 * up + 0.05 * sin(pi * up))
            for side in range(sides + 1):
                angle = 2 * pi * side / sides
                wave = cos(grooves * angle + up * 2 * pi * 1.6)
                away = Vec3(cos(angle), 0, sin(angle))
                around = Vec3(-sin(angle), 0, cos(angle))
                vertices.append(place + away * wide * (1 + 0.06 * wave) + UP * (low + (high - low) * up))
                normals.append((away + around * 0.45 * sin(grooves * angle + up * 2 * pi * 1.6)).normalized())
                colors.append(color.rgba(*(p * (0.90 + 0.10 * wave) for p in MARBLE), 1))
        for row in range(rows):
            for side in range(sides):
                a = row * (sides + 1) + side
                triangles += [a, a + sides + 1, a + 1, a + 1, a + sides + 1, a + sides + 2]
        mesh.add(vertices, normals, colors, triangles)

    def _add_pearls(self) -> None:
        """They give light, as fires do on land."""
        shells = MeshBuilder()
        for x, y in PEARLS:
            place = Vec3(x + 0.5, 0, -(y + 0.5))
            add_turned(shells, place, [(0.42, 0), (0.42, 0.12), (0.28, 0.20), (0.24, 0.46), (0.38, 0.58), (0, 0.58)], MARBLE, 20)
            back = Vec3(-0.707, 0, 0.707)
            right = Vec3(0.707, 0, 0.707)
            add_scallop(shells, place + UP * 0.58 + back * 0.36, right, (UP + back * 0.30).normalized(), 0.95, NACRE, is_hollow=True)
            add_scallop(shells, place + UP * 0.66 + back * 0.36, right, (UP * 0.10 - back).normalized(), 0.85, NACRE, is_hollow=True)
            Entity(parent=self.parent, model=ball(20), position=place + UP * 0.86, scale=0.42, color=color.rgba(0.93, 1.0, 0.95, 1))
            glow = Entity(
                parent=self.parent, model=flat_square(3.4, 3.4), shader=glow_shader, position=place + UP * 0.86 - camera.up * 1.7, rotation=camera.rotation,
            )
            add_to_picture(glow, order=6)
        self._show(paint=shells)

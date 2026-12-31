"""The hall where Minos sits. There is no roof, so the camera can see it, but the evening sun shines only through the windows."""
import random

from ursina import Entity, Vec3, color

from client.world.jars import add_jar, show_jars
from client.world.light import PLAYER_VIEW, SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.minoan import (
    BLUE, BRONZE, CREAM, DARK_RED, GYPSUM, OCHRE, RED, UP, Painting, add_blocks, add_brazier, add_column, add_paving, add_quad, add_turned, paint_griffin,
    paint_papyrus, paint_spirals, smooth_line,
)
from client.world.pieces import RgbColor, add_box
from client.world.shaders import column_shader, plain_shader, stone_shader, wood_shader
from shared.throne_hall import BASIN, BENCHES, BRAZIERS, COLUMNS, HALL, HALL_DOOR, THRONE, VESSELS, YARD_WAY

LEFT, FAR = float(HALL[0]), float(HALL[1])  # x and y of the two high walls
RIGHT, NEAR = LEFT + HALL[2], FAR + HALL[3]  # and of the low ones, which must not hide anything
HIGH, LOW, THICK = 4.4, 0.42, 0.7
WINDOWS = (14.6, 17.9, 21.2)  # y of their middles
WINDOW_WIDTH, SILL, WINDOW_TOP = 1.5, 0.95, 3.15
DOOR_X, DOOR_HALF_WIDTH = HALL_DOOR[0] + 0.5, 1.4
YARD_WAY_Y, YARD_HALF_WIDTH, LEAF_HEIGHT = YARD_WAY[1] + 0.5, 1.1, 1.25  # the door to the yard with the bulls
RUG = (18.0, 16.6, 5.0, 8.8)  # the part of the floor that is painted red
BASIN_DEPTH = 1.0
ALONG_X, TOWARD_FAR = Vec3(1, 0, 0), Vec3(0, 0, 1)
NIGHT: RgbColor = (0.045, 0.035, 0.045)
OPEN_ANGLE = 82  # degrees
WOOD: RgbColor = (0.40, 0.27, 0.16)
PLASTER_RED: RgbColor = (0.70, 0.27, 0.17)


class ThroneHall(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(53)
        self._steps = [self._add_floor, self._add_basin, self._add_walls, self._add_windows, self._add_paintings, self._add_columns, self._add_throne, self._add_furniture, self._add_yard_door]

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Let the player be seen through the columns. place: the middle of the player."""
        self.setShaderInput("watched", place)

    def _show(self, mesh: MeshBuilder, shader, shine: float = 0.05) -> Entity:
        part = Entity(parent=self, model=mesh.build(), shader=shader, double_sided=True)
        if shader is not stone_shader:
            part.set_shader_input("shine", shine)
        return part

    def _add_floor(self) -> None:
        rng, floor, night = self.random, MeshBuilder(), MeshBuilder()
        x, y, width, depth = BASIN
        flat = lambda y: 0.0
        for area in (
            (LEFT, FAR, RIGHT - LEFT, y - FAR), (x + width, y, RIGHT - x - width, depth), (LEFT, y + depth, RIGHT - LEFT, NEAR - y - depth),
            (DOOR_X - DOOR_HALF_WIDTH, NEAR, 2 * DOOR_HALF_WIDTH, 1.6), (RIGHT, YARD_WAY_Y - YARD_HALF_WIDTH, 1.8, 2 * YARD_HALF_WIDTH),
        ):
            add_quad(floor, _on_floor(area, -0.012), UP, tuple(part * 0.6 for part in GYPSUM))
            add_paving(floor, rng, area, flat, GYPSUM, size=(1.25, 1.0), gap=0.014)
        self._show(floor, stone_shader).hide(SUN_VIEW)
        rug = MeshBuilder()
        x, y, width, depth = RUG
        for i, (inset, tint) in enumerate(((0.0, CREAM), (0.10, BLUE), (0.22, CREAM), (0.30, PLASTER_RED))):
            add_quad(rug, _on_floor((x + inset, y + inset, width - 2 * inset, depth - 2 * inset), 0.014 + 0.001 * i), UP, tint)
        self._show(rug, plain_shader, 0.10).hide(SUN_VIEW)
        for area, height in (  # around the hall there is nothing to see
            ((-60, NEAR, 60 + DOOR_X - DOOR_HALF_WIDTH, 80), -0.03), ((DOOR_X + DOOR_HALF_WIDTH, NEAR, 80, 80), -0.03), ((RIGHT, -60, 90, 60 + YARD_WAY_Y - YARD_HALF_WIDTH), -0.03),
            ((RIGHT, YARD_WAY_Y + YARD_HALF_WIDTH, 90, 30 - YARD_WAY_Y - YARD_HALF_WIDTH), -0.03), ((RIGHT + 1.8, YARD_WAY_Y - YARD_HALF_WIDTH, 90, 2 * YARD_HALF_WIDTH), -0.03),
            ((DOOR_X - DOOR_HALF_WIDTH, NEAR + 1.6, 2 * DOOR_HALF_WIDTH, 80), -0.03), ((-60, -90, 150, 90 + FAR), -0.05), ((-60, -60, 60 + LEFT, 140), -0.05),
        ):
            add_quad(night, _on_floor(area, height), UP, NIGHT)
        Entity(parent=self, model=night.build(), double_sided=True).hide(SUN_VIEW)

    def _add_basin(self) -> None:
        """A small room below the floor with steps into it. A low wall stands around it."""
        rng, stone, paint = self.random, MeshBuilder(), MeshBuilder()
        x, y, width, depth = BASIN
        deep = -BASIN_DEPTH
        add_quad(stone, _on_floor((x, y, width, depth), deep), UP, tuple(part * 0.8 for part in GYPSUM))
        for corner, along, length, normal in (
            (Vec3(x, deep, -y), ALONG_X, width, -TOWARD_FAR), (Vec3(x, deep, -y - depth), TOWARD_FAR, depth, ALONG_X),
        ):
            add_blocks(stone, rng, corner, along, length, BASIN_DEPTH, normal, PLASTER_RED, size=(0.8, 0.5))
        steps = 5
        for i in range(steps):
            height = BASIN_DEPTH * (steps - i) / (steps + 1)
            add_box(stone, Vec3(x + 0.6, deep + height / 2, -y - 0.17 - 0.34 * i), Vec3(1.2, height, 0.34), GYPSUM)
        for middle, size in (
            (Vec3(x + width - 0.09, 0.26, -y - depth / 2), Vec3(0.18, 0.52, depth)), (Vec3(x + width / 2, 0.26, -y - depth + 0.09), Vec3(width, 0.52, 0.18)),
        ):
            add_box(stone, middle, size, GYPSUM)
            add_box(paint, middle + UP * 0.29, Vec3(size.x + 0.05, 0.07, size.z + 0.05), DARK_RED)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)

    def _add_walls(self) -> None:
        rng, stone, paint = self.random, MeshBuilder(), MeshBuilder()
        width, depth = RIGHT - LEFT, NEAR - FAR
        # The far wall is plastered, see _add_paintings; the left one has windows.
        add_quad(stone, [Vec3(LEFT, 0, -FAR), Vec3(RIGHT, 0, -FAR), Vec3(RIGHT, HIGH, -FAR), Vec3(LEFT, HIGH, -FAR)], -TOWARD_FAR, CREAM)
        half, at = WINDOW_WIDTH / 2, NEAR
        for middle in (*reversed(WINDOWS), None):
            end = FAR if middle is None else middle + half
            add_quad(stone, [Vec3(LEFT, 0, -at), Vec3(LEFT, 0, -end), Vec3(LEFT, HIGH, -end), Vec3(LEFT, HIGH, -at)], ALONG_X, CREAM)
            if middle is not None:
                at = middle - half
                for low, high in ((0, SILL), (WINDOW_TOP, HIGH)):
                    add_quad(stone, [Vec3(LEFT, low, -end), Vec3(LEFT, low, -at), Vec3(LEFT, high, -at), Vec3(LEFT, high, -end)], ALONG_X, CREAM)
        for center, size in (  # the tops of the high walls
            (Vec3((LEFT + RIGHT) / 2, HIGH - 0.10, -FAR + THICK / 2), Vec3(width + 2 * THICK, 0.24, THICK + 0.05)),
            (Vec3(LEFT - THICK / 2, HIGH - 0.10, -(FAR + NEAR) / 2), Vec3(THICK + 0.05, 0.24, depth)),
        ):
            add_box(paint, center, size, DARK_RED)
        sides = ((LEFT - THICK, DOOR_X - DOOR_HALF_WIDTH), (DOOR_X + DOOR_HALF_WIDTH, RIGHT + THICK))
        for start, end in sides:
            add_box(stone, Vec3((start + end) / 2, LOW / 2, -NEAR - THICK / 2), Vec3(end - start, LOW, THICK), GYPSUM)
            add_box(paint, Vec3((start + end) / 2, LOW + 0.02, -NEAR - THICK / 2), Vec3(end - start + 0.04, 0.06, THICK + 0.04), DARK_RED)
        for start, end in ((FAR, YARD_WAY_Y - YARD_HALF_WIDTH), (YARD_WAY_Y + YARD_HALF_WIDTH, NEAR)):
            add_box(stone, Vec3(RIGHT + THICK / 2, LOW / 2, -(start + end) / 2), Vec3(THICK, LOW, end - start), GYPSUM)
            add_box(paint, Vec3(RIGHT + THICK / 2, LOW + 0.02, -(start + end) / 2), Vec3(THICK + 0.04, 0.06, end - start), DARK_RED)
        for side in (-1, 1):  # the posts of the door
            add_box(paint, Vec3(DOOR_X + side * (DOOR_HALF_WIDTH + 0.13), 0.55, -NEAR - THICK / 2), Vec3(0.26, 1.1, THICK + 0.12), RED)
            add_box(paint, Vec3(RIGHT + THICK / 2, 0.68, -YARD_WAY_Y + side * (YARD_HALF_WIDTH + 0.13)), Vec3(THICK + 0.12, 1.36, 0.26), RED)
        self._show(stone, stone_shader).hide(SUN_VIEW)
        self._show(paint, plain_shader).hide(SUN_VIEW)

    def _add_windows(self) -> None:
        """Behind them are the evening sky and the sea. Another wall, which only the sun meets, lets in the light just there."""
        paint, sky, shade = MeshBuilder(), MeshBuilder(), MeshBuilder()
        half, middle_height, height = WINDOW_WIDTH / 2, (SILL + WINDOW_TOP) / 2, WINDOW_TOP - SILL
        inner = LEFT - THICK
        for y in WINDOWS:
            for side in (-1, 0, 1):
                wide = 0.16 if side else 0.09
                add_box(paint, Vec3(LEFT, middle_height, -y + side * half), Vec3(0.18 if side else 0.10, height + 0.16, wide), RED)
            for up in (SILL, WINDOW_TOP):
                add_box(paint, Vec3(LEFT, up, -y), Vec3(0.22, 0.15, WINDOW_WIDTH + 0.34), RED)
            add_quad(paint, [Vec3(LEFT, SILL, -y - half), Vec3(LEFT, SILL, -y + half), Vec3(inner, SILL, -y + half), Vec3(inner, SILL, -y - half)], UP, GYPSUM)
            add_quad(paint, [Vec3(LEFT, SILL, -y + half), Vec3(inner, SILL, -y + half), Vec3(inner, WINDOW_TOP, -y + half), Vec3(LEFT, WINDOW_TOP, -y + half)], -TOWARD_FAR, GYPSUM)
            colors = ((0.10, 0.20, 0.30), (0.16, 0.26, 0.36), (0.98, 0.62, 0.30), (0.86, 0.50, 0.42), (0.52, 0.42, 0.56))
            levels = (SILL - 0.7, 1.55, 1.57, 2.1, WINDOW_TOP + 0.1)
            for (low, first), (high, last) in zip(zip(levels, colors), zip(levels[1:], colors[1:])):
                corners = [Vec3(inner - 0.02, up, -y + side * (half + 0.4)) for side, up in ((-1, low), (1, low), (1, high), (-1, high))]
                sky.add(corners, [ALONG_X] * 4, [color.rgba(*first, 1)] * 2 + [color.rgba(*last, 1)] * 2, [0, 1, 2, 0, 2, 3])
        self._show(paint, plain_shader).hide(SUN_VIEW)
        Entity(parent=self, model=sky.build(), double_sided=True).hide(SUN_VIEW)
        outside = inner - 0.1
        edges = [-60.0, *(y + side * half for y in WINDOWS for side in (-1, 1)), 90.0]
        for i, (start, end) in enumerate(zip(edges, edges[1:])):
            for low, high in ((-3, SILL), (WINDOW_TOP, 40)) if i % 2 else ((-3, 40),):
                add_quad(shade, [Vec3(outside, low, -start), Vec3(outside, low, -end), Vec3(outside, high, -end), Vec3(outside, high, -start)], ALONG_X, CREAM)
        self._show(shade, plain_shader).hide(PLAYER_VIEW)

    def _add_paintings(self) -> None:
        """Griffins among flowers, as on the walls of the real hall of Knossos."""
        mesh = MeshBuilder()
        far = Painting(mesh, Vec3(LEFT, 0, -FAR), ALONG_X, -TOWARD_FAR)
        width = RIGHT - LEFT
        middle = THRONE[0] + 0.5 - LEFT
        self._paint_bands(far, width)
        for is_mirrored in (False, True):
            side = far.move(middle, 0.95, is_mirrored)
            for start in (-3.45, -6.95):
                paint_papyrus(side.move(start - 0.45), 0, 1.45, -0.06)
                paint_papyrus(side.move(start - 0.15), 0, 1.10, 0.05)
                paint_griffin(side.move(start, 0.05))
                side.next_layer()
        left = Painting(mesh, Vec3(LEFT, 0, -NEAR), TOWARD_FAR, ALONG_X)
        depth = NEAR - FAR
        left.band(0, depth, 0, 0.62, DARK_RED)
        left.band(0, depth, 3.42, 3.98, CREAM)
        left.next_layer()
        left.band(0, depth, 0.62, 0.70, BLUE)
        for up in (3.38, 3.96):
            left.band(0, depth, up, up + 0.07, RED)
        paint_spirals(left, 0.1, depth - 0.1, 3.70, 0.40, BLUE)
        self._show(mesh, plain_shader).hide(SUN_VIEW)

    @staticmethod
    def _paint_bands(wall: Painting, width: float) -> None:
        """Wavy land: red, light and ochre stripes, one above another."""
        wall.band(0, width, 0, 0.80, DARK_RED)
        wall.band(0, width, 0.80, 3.38, PLASTER_RED)
        wall.next_layer()
        for low, high, tint, shift in ((0.86, 1.30, (0.86, 0.62, 0.40), 0.0), (1.95, 2.45, (0.90, 0.80, 0.62), 1.3)):
            tops = [[(width * i / 9, level + 0.13 * (1 if (i + n) % 2 else -1)) for i in range(10)] for n, level in enumerate((low, high))]
            wall.shape([*smooth_line(tops[0]), *reversed(smooth_line(tops[1]))], tint)
        wall.next_layer()
        for low, high, tint in ((0.78, 0.86, BLUE), (3.38, 3.98, CREAM), (3.36, 3.44, RED), (3.94, 4.02, RED)):
            wall.band(0, width, low, high, tint)
        wall.next_layer()
        paint_spirals(wall, 0.1, width - 0.1, 3.69, 0.40, BLUE)
        wall.next_layer()

    def _add_columns(self) -> None:
        """Without the beams on them: those would hide Minos and the player."""
        columns = MeshBuilder()
        for x, y in COLUMNS:
            add_column(columns, Vec3(x + 0.5, 0, -(y + 0.5)), 3.7, 0.27)
        self._show(columns, column_shader, 0.10)

    def _add_throne(self) -> None:
        """A seat of white stone. The edge of its high back is wavy, like a leaf."""
        mesh = MeshBuilder()
        x, y = THRONE[0] + 0.5, THRONE[1]
        white = (0.98, 0.95, 0.88)
        front, thick = -y - 0.10, 0.14
        outline = [(0.25, 0.0), (0.27, 0.35), (0.33, 0.55), (0.29, 0.75), (0.32, 0.93), (0.27, 1.10), (0.25, 1.26), (0.15, 1.36), (0.08, 1.46), (0.0, 1.49)]
        edge = smooth_line([(-a, b) for a, b in outline] + [(a, b) for a, b in reversed(outline[:-1])], steps=4)
        back = Painting(mesh, Vec3(x, 0, front - thick), ALONG_X, -TOWARD_FAR)
        back.shape(edge[::-1], white)
        for (ax, ay), (bx, by) in zip(edge, edge[1:]):
            normal = Vec3(-(by - ay), bx - ax, 0).normalized()
            add_quad(mesh, [Vec3(x + ax, ay, front), Vec3(x + bx, by, front), Vec3(x + bx, by, front - thick - 0.016), Vec3(x + ax, ay, front - thick - 0.016)], normal, white)
        add_box(mesh, Vec3(x, 0.25, front - 0.36), Vec3(0.52, 0.50, 0.50), white)
        add_box(mesh, Vec3(x, 0.52, front - 0.38), Vec3(0.60, 0.07, 0.56), white)
        add_box(mesh, Vec3(x, 0.05, front - 0.45), Vec3(1.0, 0.10, 0.95), GYPSUM)
        self._show(mesh, plain_shader, 0.14)
        benches = MeshBuilder()
        for bench_x, bench_y, width, _ in BENCHES:
            middle = Vec3(bench_x + width / 2, 0, -bench_y - 0.27)
            add_box(benches, middle + UP * 0.20, Vec3(width, 0.40, 0.46), GYPSUM)
            add_box(benches, middle + UP * 0.43, Vec3(width + 0.06, 0.08, 0.54), GYPSUM)
            for i in range(int(width / 0.75)):
                add_box(benches, Vec3(bench_x + 0.375 + 0.75 * i, 0.20, -bench_y - 0.51), Vec3(0.10, 0.38, 0.04), (0.80, 0.74, 0.64))
        self._show(benches, stone_shader)

    def _add_furniture(self) -> None:
        for x, y in BRAZIERS:
            add_brazier(self, Vec3(x + 0.5, 0, -(y + 0.5)), 0.95)
        jars, bowl = MeshBuilder(), MeshBuilder()
        for x, y in VESSELS:
            add_jar(jars, Vec3(x + 0.5, 0, -(y + 0.5)), self.random.uniform(1.4, 1.8), "store", x)
        show_jars(self, jars)
        x, y, width, _ = BASIN
        outline = [(0.16, 0.0), (0.18, 0.05), (0.13, 0.12), (0.30, 0.24), (0.46, 0.40), (0.50, 0.50), (0.46, 0.51), (0.40, 0.40), (0.0, 0.27)]
        add_turned(bowl, Vec3(x + width - 0.8, -BASIN_DEPTH, -y - 2.8), outline, (0.42, 0.24, 0.30), 32)
        self._show(bowl, plain_shader, 0.35)

    def _add_yard_door(self) -> None:
        """Two low leaves of wood, so that they hide nobody."""
        self.leaves = []
        for side in (-1, 1):
            wood, metal = MeshBuilder(), MeshBuilder()
            wide = (YARD_HALF_WIDTH - 0.01) / 4
            for i in range(4):
                shade = self.random.uniform(0.80, 1.1)
                add_box(wood, Vec3(0, LEAF_HEIGHT / 2, -side * wide * (i + 0.5)), Vec3(0.09, LEAF_HEIGHT, wide - 0.015), tuple(part * shade for part in WOOD))
            for up in (0.30, LEAF_HEIGHT - 0.25):
                add_box(metal, Vec3(-0.055, up, -side * YARD_HALF_WIDTH / 2), Vec3(0.025, 0.09, YARD_HALF_WIDTH - 0.10), BRONZE)
            leaf = Entity(parent=self, position=Vec3(RIGHT + THICK / 2, 0, -YARD_WAY_Y + side * YARD_HALF_WIDTH))
            Entity(parent=leaf, model=wood.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.8)
            Entity(parent=leaf, model=metal.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.45)
            self.leaves.append((leaf, side))

    def open_yard(self, is_open: bool) -> None:
        """The leaves stand away from the hall."""
        for leaf, side in self.leaves:
            leaf.rotation_y = -side * OPEN_ANGLE if is_open else 0


def _on_floor(area: tuple[float, float, float, float], height: float) -> list[Vec3]:
    x, y, width, depth = area
    return [Vec3(x, height, -y - depth), Vec3(x + width, height, -y - depth), Vec3(x + width, height, -y), Vec3(x, height, -y)]

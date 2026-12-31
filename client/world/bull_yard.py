"""The yard in the middle of the palace, where people leap over bulls. The evening sun comes over its low walls."""
import random
from math import cos, sin

from ursina import Entity, Vec3, color

from client.world.bull_painting import HEIGHT as PICTURE_HEIGHT
from client.world.bull_painting import LENGTH as PICTURE_LENGTH
from client.world.bull_painting import paint_frame, paint_leap
from client.world.jars import add_jar, show_jars
from client.world.labyrinth_door import HEIGHT as LABYRINTH_HEIGHT
from client.world.labyrinth_door import LEFT as LABYRINTH_LEFT
from client.world.labyrinth_door import RIGHT as LABYRINTH_RIGHT
from client.world.labyrinth_door import LabyrinthDoor
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder, surface_mesh
from client.world.minoan import (
    BRONZE, CORNICE, CREAM, DARK_RED, GYPSUM, RED, UP, Flat, Painting, add_blocks, add_brazier, add_column, add_cornice, add_horns, add_paving,
    add_quad, add_window, long_size, smooth_line,
)
from client.world.palace import EARTH, GLOW, PLASTER
from client.world.pieces import RgbColor, add_box, add_stick
from client.world.shaders import column_shader, plain_shader, stone_shader, terrain_shader, wood_shader
from client.world.terrain import smooth_noise
from shared.bull_yard import AXES, FIRES, GATE, HORNS, JARS, PORCH_COLUMNS, SAND, STANDS, YARD, YARD_DOOR

LEFT, FAR = float(YARD[0]), float(YARD[1])  # x and y of the two high walls
RIGHT, NEAR = LEFT + YARD[2], FAR + YARD[3]  # and of the low ones, which must not hide anything
FIRST, SECOND, LOW, THICK = 3.7, 2.5, 0.45, 0.7  # heights of the two floors and of the low walls, and how thick those are
UPPER_BACK = 1.7  # how far behind the edge of the first floor the second one stands
DOOR_Y, DOOR_WIDTH, DOOR_HEIGHT, DOOR_DEPTH = YARD_DOOR[1] + 0.5, 1.9, 2.4, 1.6
PORCH_OUT, PORCH_HEIGHT = 1.15, 2.95  # a deeper roof would hide who stands in the door
STEP = 0.36  # height of one step of the stands
ROOFS_LOW = -1.3  # the palace goes down the hill, so the roofs behind the low walls are lower than the yard
ALONG_X, TOWARD_FAR = Vec3(1, 0, 0), Vec3(0, 0, 1)
WOOD: RgbColor = (0.40, 0.27, 0.16)
HOLLOW: RgbColor = (0.36, 0.26, 0.17)  # a track in the sand
HILLS: RgbColor = (0.42, 0.38, 0.24)


class BullYard(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(54)
        self._steps = [
            self._add_paving, self._add_sand, self._add_far_wall, self._add_left_wall, self._add_far_rooms, self._add_left_rooms, self._add_picture, self._add_stands,
            self._add_porch, self._add_gate, self._add_labyrinth_door, self._add_low_walls, self._add_roofs, self._add_axes, self._add_furniture,
        ]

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
        if shader is wood_shader:
            part.set_shader_input("grain_size", 0.8)
        elif shader is not stone_shader:
            part.set_shader_input("shine", shine)
        return part

    # --- The ground ---

    def _add_paving(self) -> None:
        stone = MeshBuilder()
        x, y, width, depth = SAND
        for area in (
            (LEFT, FAR, RIGHT - LEFT, y - FAR), (LEFT, y + depth, RIGHT - LEFT, NEAR - y - depth), (LEFT, y, x - LEFT, depth), (x + width, y, RIGHT - x - width, depth),
        ):
            add_quad(stone, _on_floor(area, -0.012), UP, tuple(part * 0.55 for part in GYPSUM))
            add_paving(stone, self.random, area, lambda y: 0.0, GYPSUM, size=(1.35, 1.0), gap=0.016)
        for middle, size in (  # a low edge keeps the sand in its place
            (Vec3(x + width / 2, 0.02, -y), Vec3(width + 0.3, 0.09, 0.3)), (Vec3(x + width / 2, 0.02, -y - depth), Vec3(width + 0.3, 0.09, 0.3)),
            (Vec3(x, 0.02, -y - depth / 2), Vec3(0.3, 0.09, depth)), (Vec3(x + width, 0.02, -y - depth / 2), Vec3(0.3, 0.09, depth)),
        ):
            add_box(stone, middle, size, (0.86, 0.79, 0.66))
        self._show(stone, stone_shader).hide(SUN_VIEW)

    def _add_sand(self) -> None:
        """Trodden by hooves."""
        left, far, width, depth = SAND
        apart = 0.25

        def height(x: float, z: float) -> float:
            return 0.012 + 0.030 * smooth_noise(x * 1.1, z * 1.1, 8) + 0.012 * smooth_noise(x * 3.1, z * 3.1, 9)

        def point(x: float, z: float):
            normal = Vec3(height(x - apart, z) - height(x + apart, z), 2 * apart, height(x, z - apart) - height(x, z + apart)).normalized()
            return height(x, z), normal, color.rgba(0, 0, 0.12 + 0.36 * smooth_noise(x * 0.45, z * 0.45, 10), 1)

        xs = [left + apart * i for i in range(int(width / apart) + 1)]
        zs = [-far - apart * i for i in range(int(depth / apart) + 1)]
        Entity(parent=self, shader=terrain_shader, model=surface_mesh(xs, zs, point)).hide(SUN_VIEW)
        rng, tracks = self.random, MeshBuilder()
        for _ in range(9):  # every bull ran in a wide curve
            x, y, way, turn = rng.uniform(left + 2, left + width - 2), rng.uniform(far + 2, far + depth - 2), rng.uniform(0, 6.28), rng.uniform(-0.16, 0.16)
            for step in range(26):
                ahead = Vec3(1, 0, 0) * cos(way) + Vec3(0, 0, 1) * sin(way)
                aside = Vec3(-ahead.z, 0, ahead.x)
                x, y, way = x + ahead.x * 0.62, y - ahead.z * 0.62, way + turn
                if not (left + 0.4 < x < left + width - 0.4 and far + 0.4 < y < far + depth - 0.4):
                    break
                spot = Vec3(x, height(x, -y) + 0.006, -y) + aside * (0.17 if step % 2 else -0.17)
                for side in (-1, 1):  # two halves of a hoof
                    half = [(-0.075, 0.012), (0.0, 0.010), (0.085, 0.016), (0.055, 0.050), (-0.02, 0.060), (-0.07, 0.045)]
                    corners = [spot + ahead * a + aside * side * b for a, b in half]
                    tracks.add(corners, [UP] * 6, [color.rgba(*HOLLOW, 1)] * 6, [0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5])
        self._show(tracks, plain_shader, 0.0).hide(SUN_VIEW)

    # --- The high walls ---

    def _add_far_wall(self) -> None:
        stone, paint = MeshBuilder(), MeshBuilder()
        for start, end, low in ((LEFT, LABYRINTH_LEFT, 0.0), (LABYRINTH_LEFT, LABYRINTH_RIGHT, LABYRINTH_HEIGHT), (LABYRINTH_RIGHT, RIGHT, 0.0)):
            add_blocks(stone, self.random, Vec3(start, low, -FAR), ALONG_X, end - start, FIRST - low, -TOWARD_FAR)
        add_cornice(paint, Vec3(LEFT, FIRST, -FAR), ALONG_X, RIGHT - LEFT, -TOWARD_FAR)
        add_window(paint, Vec3(LEFT + 2.0, 1.5, -FAR), ALONG_X, -TOWARD_FAR, 1.35)
        # the end of the wall
        add_blocks(stone, self.random, Vec3(RIGHT, 0, -FAR), TOWARD_FAR, 5.0, FIRST, ALONG_X)
        add_cornice(paint, Vec3(RIGHT, FIRST, -FAR), TOWARD_FAR, 5.0, ALONG_X)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)

    def _add_left_wall(self) -> None:
        stone, paint, inside = MeshBuilder(), MeshBuilder(), MeshBuilder()
        near_side, far_side = DOOR_Y + DOOR_WIDTH / 2, DOOR_Y - DOOR_WIDTH / 2
        for start, end in ((NEAR, near_side), (far_side, FAR)):
            add_blocks(stone, self.random, Vec3(LEFT, 0, -start), TOWARD_FAR, start - end, FIRST, ALONG_X)
        above = Vec3(LEFT, DOOR_HEIGHT, -near_side)
        add_quad(stone, [above, above + TOWARD_FAR * DOOR_WIDTH, above + TOWARD_FAR * DOOR_WIDTH + UP * (FIRST - DOOR_HEIGHT), above + UP * (FIRST - DOOR_HEIGHT)], ALONG_X, GYPSUM)
        add_cornice(paint, Vec3(LEFT, FIRST, -NEAR), TOWARD_FAR, NEAR - FAR, ALONG_X)
        for y in (9.4, 12.6, 25.0, 28.2):
            add_window(paint, Vec3(LEFT, 1.5, -y), TOWARD_FAR, ALONG_X, 1.35)
        add_blocks(stone, self.random, Vec3(LEFT - 6, 0, -NEAR), ALONG_X, 6.0, FIRST, -TOWARD_FAR)  # the end of the wall
        add_cornice(paint, Vec3(LEFT - 6, FIRST, -NEAR), ALONG_X, 6.0, -TOWARD_FAR)
        for y in (near_side, far_side):
            add_box(paint, Vec3(LEFT + 0.04, DOOR_HEIGHT / 2, -y), Vec3(0.20, DOOR_HEIGHT, 0.22), RED)
        add_box(paint, Vec3(LEFT + 0.05, DOOR_HEIGHT + 0.10, -DOOR_Y), Vec3(0.24, 0.26, DOOR_WIDTH + 0.5), RED)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)
        deep = LEFT - DOOR_DEPTH  # the light of the hall is seen in the door
        light, dark = color.rgba(*GLOW, 1), color.rgba(*(part * 0.32 for part in GLOW), 1)
        for corners, tints in (
            ([Vec3(deep, 0, -near_side), Vec3(deep, 0, -far_side), Vec3(deep, DOOR_HEIGHT, -far_side), Vec3(deep, DOOR_HEIGHT, -near_side)], (light, light, dark, dark)),
            *(([Vec3(LEFT, 0, -y), Vec3(deep, 0, -y), Vec3(deep, DOOR_HEIGHT, -y), Vec3(LEFT, DOOR_HEIGHT, -y)], (dark, light, dark, dark)) for y in (near_side, far_side)),
            ([Vec3(LEFT, 0.015, -near_side), Vec3(LEFT, 0.015, -far_side), Vec3(deep, 0.015, -far_side), Vec3(deep, 0.015, -near_side)], (dark, dark, light, light)),
        ):
            inside.add(corners, [UP] * 4, tints, [0, 1, 2, 0, 2, 3])
        Entity(parent=self, model=inside.build(), double_sided=True).hide(SUN_VIEW)  # it shines by itself

    @staticmethod
    def _add_row_of_horns(stone: MeshBuilder, start: Vec3, along: Vec3, length: float, size: float) -> None:
        count = round(length / (size * 1.6))
        for i in range(count):
            add_horns(stone, start + along * (length * (i + 0.5) / count), size, size * 0.85, 0.20, along)

    def _add_far_rooms(self) -> None:
        self._add_upper_floor(Vec3(LEFT - UPPER_BACK, FIRST + CORNICE, -FAR + UPPER_BACK), ALONG_X, RIGHT - LEFT + UPPER_BACK, -TOWARD_FAR)

    def _add_left_rooms(self) -> None:
        self._add_upper_floor(Vec3(LEFT - UPPER_BACK, FIRST + CORNICE, -NEAR), TOWARD_FAR, NEAR - FAR + UPPER_BACK, ALONG_X)

    def _add_upper_floor(self, corner: Vec3, along: Vec3, length: float, normal: Vec3) -> None:
        """Rooms with open sides look down into the yard. corner: the lower left one of their back wall."""
        stone, paint, columns = MeshBuilder(), MeshBuilder(), MeshBuilder()
        end = corner + along * length
        add_quad(stone, [corner, end, end + UP * SECOND, corner + UP * SECOND], normal, PLASTER)
        for up in (0.10, SECOND - 0.09):
            add_box(paint, corner + along * length / 2 + UP * up, long_size(along, length, 0.19, 0.10), DARK_RED)
        for i in range(round(length / 2.6)):
            add_window(paint, corner + along * (2.6 * (i + 0.5)) + UP * 0.8, along, normal, 1.1)
        out = normal * (UPPER_BACK - 0.45)
        for i in range(round(length / 2.6) + 1):  # between the windows
            add_column(columns, corner + along * min(2.6 * i + 0.3, length - 0.3) + out, SECOND, 0.17)
        top = corner + UP * SECOND
        add_cornice(paint, top + out * 1.2, along, length, normal)
        behind = -normal * 9
        high = UP * (CORNICE + 0.02)
        front = out * 1.2
        add_quad(stone, [top + front + high, top + front + along * length + high, top + along * length + behind + high, top + behind + high], UP, EARTH)
        low = [corner + normal * UPPER_BACK, end + normal * UPPER_BACK, end, corner]
        add_quad(stone, [point + UP * 0.02 for point in low], UP, EARTH)
        self._add_row_of_horns(stone, top + front + high, along, length, 1.1)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)
        self._show(columns, plain_shader, 0.10)

    def _add_picture(self) -> None:
        mesh = MeshBuilder()
        left, low = STANDS[0] + 0.1, 3 * STEP + 0.12
        width, height = STANDS[2] - 0.2, FIRST - low - 0.12
        size = (height - 0.42) / PICTURE_HEIGHT
        wall = Painting(mesh, Vec3(left, low, -FAR), ALONG_X, -TOWARD_FAR)
        paint_frame(wall, width, height)
        half = width / 2
        for middle, is_mirrored in ((half * 0.51, False), (half * 1.49, True)):
            shift = PICTURE_LENGTH * size / 2
            part = wall.move(middle + (shift if is_mirrored else -shift), 0.20, is_mirrored)
            paint_leap(part, size)
        self._show(mesh, plain_shader)

    def _add_stands(self) -> None:
        stone, x, y, width, depth = MeshBuilder(), *STANDS
        rng = self.random
        for i in range(3):
            front = depth * (3 - i) / 3
            low, at = STEP * i, 0.0
            while at < width - 0.01:  # long stones, each a little different
                wide = min(rng.uniform(1.4, 2.4), width - at)
                wide = width - at if width - at - wide < 0.7 else wide
                shade = rng.uniform(0.86, 1.04)
                add_box(stone, Vec3(x + at + wide / 2, low + STEP / 2, -y - front / 2), Vec3(wide - 0.025, STEP - 0.01, front), tuple(part * shade for part in GYPSUM))
                at += wide
        self._show(stone, stone_shader)

    def _add_porch(self) -> None:
        """A small roof on two columns over the door."""
        stone, paint, columns = MeshBuilder(), MeshBuilder(), MeshBuilder()
        far, near = PORCH_COLUMNS[0][1] - 0.1, PORCH_COLUMNS[1][1] + 1.1
        out = LEFT + PORCH_OUT
        for x, y in PORCH_COLUMNS:
            add_column(columns, Vec3(x + 0.5, 0, -(y + 0.5)), PORCH_HEIGHT, 0.24)
        for up in (PORCH_HEIGHT, PORCH_HEIGHT + CORNICE):
            add_quad(stone, _on_floor((LEFT, far, PORCH_OUT, near - far), up), UP if up > PORCH_HEIGHT else -UP, EARTH)
        add_cornice(paint, Vec3(out, PORCH_HEIGHT, -near), TOWARD_FAR, near - far, ALONG_X)
        for y, normal in ((near, -TOWARD_FAR), (far, TOWARD_FAR)):
            add_cornice(paint, Vec3(LEFT, PORCH_HEIGHT, -y), ALONG_X, PORCH_OUT, normal)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)
        self._show(columns, column_shader, 0.10)

    def _add_gate(self) -> None:
        """Two heavy leaves of wood with bronze on them."""
        wood, frame, metal = MeshBuilder(), MeshBuilder(), MeshBuilder()
        x, y, width, _ = GATE
        left, right, high, front = x + 0.15, x + width - 0.15, 2.65, -float(y) - 0.07
        middle = (left + right) / 2
        planks = 10
        for i in range(planks):
            wide = (right - left) / planks
            shade = self.random.uniform(0.80, 1.1)
            add_box(wood, Vec3(left + wide * (i + 0.5), high / 2, front), Vec3(wide - 0.02, high, 0.12), tuple(part * shade for part in WOOD))
        for up in (0.45, 1.35, 2.25):
            for start, end in ((left + 0.06, middle - 0.04), (middle + 0.04, right - 0.06)):
                add_box(metal, Vec3((start + end) / 2, up, front - 0.075), Vec3(end - start, 0.13, 0.03), BRONZE)
                for i in range(5):
                    add_box(metal, Vec3(start + (end - start) * (i + 0.5) / 5, up, front - 0.10), Vec3(0.055, 0.055, 0.03), (0.70, 0.50, 0.24))
        for side in (left - 0.13, right + 0.13):
            add_box(frame, Vec3(side, high / 2 + 0.05, front), Vec3(0.28, high + 0.1, 0.24), RED)
        add_box(frame, Vec3(middle, high + 0.16, front), Vec3(right - left + 0.75, 0.30, 0.28), RED)
        self._show(wood, wood_shader)
        self._show(frame, plain_shader)
        self._show(metal, plain_shader, 0.45)

    def _add_labyrinth_door(self) -> None:
        self.labyrinth_door = LabyrinthDoor(self)

    # --- The low walls and what is behind them ---

    def _add_low_walls(self) -> None:
        stone, paint = MeshBuilder(), MeshBuilder()
        for middle, along, length in (
            (Vec3((LEFT + RIGHT + THICK) / 2, 0, -NEAR - THICK / 2), ALONG_X, RIGHT + THICK - LEFT), (Vec3(RIGHT + THICK / 2, 0, -(FAR + NEAR) / 2), TOWARD_FAR, NEAR - FAR),
        ):
            add_box(stone, middle + UP * (LOW + ROOFS_LOW) / 2, long_size(along, length, LOW - ROOFS_LOW, THICK), GYPSUM)
            add_box(paint, middle + UP * (LOW + 0.03), long_size(along, length + 0.05, 0.07, THICK + 0.05), DARK_RED)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)

    def _add_roofs(self) -> None:
        stone, paint, hills = MeshBuilder(), MeshBuilder(), MeshBuilder()
        right, near = RIGHT + THICK, NEAR + THICK
        for area in ((right, FAR - 5, 11, near - FAR + 5), (LEFT - 6, near, right - LEFT + 17, 9)):
            add_quad(stone, _on_floor(area, ROOFS_LOW), UP, EARTH)
        for x, y, width, depth, high in (
            (35.0, 5.0, 5.0, 6.0, 1.0), (34.0, 14.5, 4.5, 5.0, 0.45), (36.0, 23.0, 5.0, 6.5, 0.7), (12.0, 35.5, 7.0, 4.5, 0.3), (24.0, 36.0, 6.0, 4.0, 0.0),
        ):
            top = ROOFS_LOW + 1.2 + high
            for corner, along, length, normal in (
                (Vec3(x, ROOFS_LOW, -y - depth), ALONG_X, width, -TOWARD_FAR), (Vec3(x + width, ROOFS_LOW, -y - depth), TOWARD_FAR, depth, ALONG_X),
                (Vec3(x, ROOFS_LOW, -y), ALONG_X, width, TOWARD_FAR), (Vec3(x, ROOFS_LOW, -y - depth), TOWARD_FAR, depth, -ALONG_X),
            ):
                end = corner + along * length
                add_quad(stone, [corner, end, end + UP * (top - ROOFS_LOW), corner + UP * (top - ROOFS_LOW)], normal, PLASTER)
                add_box(paint, corner + along * length / 2 + UP * (top - ROOFS_LOW), long_size(along, length + 0.1, 0.16, 0.14), DARK_RED)
            add_quad(stone, _on_floor((x, y, width, depth), top), UP, EARTH)
        self._show(stone, stone_shader)
        self._show(paint, plain_shader)
        add_quad(hills, _on_floor((-70, -70, 190, 190), -7.0), UP, HILLS)  # far below, in the haze of the evening
        self._show(hills, plain_shader, 0.0).hide(SUN_VIEW)

    # --- What stands in the yard ---

    def _add_axes(self) -> None:
        stone, metal = MeshBuilder(), MeshBuilder()
        half: list[Flat] = [(0.035, 0.10), (0.16, 0.13), (0.30, 0.24), (0.42, 0.42), (0.50, 0.24), (0.525, 0.0)]  # of the upper right quarter
        quarter = smooth_line(half, steps=4)
        right = [*quarter, *((a, -b) for a, b in reversed(quarter[:-1]))]
        outline = [*right, *((-a, -b) for a, b in right)]
        for x, y in AXES:
            foot = Vec3(x + 0.5, 0, -(y + 0.5))
            for i, wide in enumerate((0.86, 0.64, 0.44)):
                add_box(stone, foot + UP * (0.10 + 0.20 * i), Vec3(wide, 0.20, wide), (0.62, 0.58, 0.55))
            add_stick(metal, [foot + UP * 0.5, foot + UP * 1.5, foot + UP * 2.35], [0.040, 0.032, 0.028], BRONZE, 12)
            blade = foot + UP * 2.05
            for side in (-1, 1):
                face = Painting(metal, blade, TOWARD_FAR, ALONG_X * side)
                face.shape(outline, (0.74, 0.50, 0.22))
            for (ax, ay), (bx, by) in zip(outline, [*outline[1:], outline[0]]):
                normal = Vec3(0, -(bx - ax), by - ay).normalized()
                corners = [blade + TOWARD_FAR * a + UP * b + ALONG_X * side * 0.016 for a, b, side in ((ax, ay, -1), (bx, by, -1), (bx, by, 1), (ax, ay, 1))]
                add_quad(metal, corners, normal, (0.80, 0.58, 0.28))
        self._show(stone, stone_shader)
        self._show(metal, plain_shader, 0.55)

    def _add_furniture(self) -> None:
        for x, y in FIRES:
            add_brazier(self, Vec3(x + 0.5, 0, -(y + 0.5)), 1.05)
        jars, stone = MeshBuilder(), MeshBuilder()
        for x, y in JARS:
            add_jar(jars, Vec3(x + 0.5, 0, -(y + 0.5)), self.random.uniform(1.7, 2.2), "store", x)
        show_jars(self, jars)
        x, y, width, depth = HORNS
        middle = Vec3(x + width / 2, 0, -y - depth / 2)
        add_box(stone, middle + UP * 0.22, Vec3(0.95, 0.44, depth), GYPSUM)
        add_box(stone, middle + UP * 0.48, Vec3(1.05, 0.10, depth + 0.1), CREAM)
        add_horns(stone, middle + UP * 0.53, 2.5, 1.9, 0.42, TOWARD_FAR)
        self._show(stone, stone_shader)


def _on_floor(area: tuple[float, float, float, float], height: float) -> list[Vec3]:
    x, y, width, depth = area
    return [Vec3(x, height, -y - depth), Vec3(x + width, height, -y - depth), Vec3(x + width, height, -y), Vec3(x, height, -y)]

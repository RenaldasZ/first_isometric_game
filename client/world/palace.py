"""The palace of Minos, seen from the yard: walls of cut stone, red columns, painted plaster and stone horns on the roofs."""
import random

from ursina import Entity, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.minoan import (
    BLACK, BLUE, CREAM, DARK_RED, GYPSUM, OCHRE, RED, UP, Painting, add_blocks, add_brazier, add_column, add_horns, add_quad, paint_shield, paint_spirals,
)
from client.world.pieces import RgbColor, add_box, add_jar
from client.world.shaders import column_shader, plain_shader, stone_shader
from shared.crete import COLUMNS, FIRES, HILL, JARS, PALACE_DOOR, PALACE_FROM, PALACE_FRONT, PALACE_TO, PORCH

FIRST, CORNICE, SECOND = 3.1, 0.42, 2.5  # heights of the ground floor, of the painted edge above every floor, and of the upper floor
BACK = 3.0  # y of the far wall
DOOR_WIDTH, DOOR_HEIGHT, DOOR_DEPTH = 2.2, 2.45, 1.6
DOOR_X = PALACE_DOOR[0] + 0.5
RIGHT, NEAR_WAY = Vec3(1, 0, 0), Vec3(0, 0, -1)  # along the front, and toward the yard
PLASTER: RgbColor = (0.94, 0.84, 0.66)
EARTH: RgbColor = (0.80, 0.70, 0.55)
GLOW: RgbColor = (0.95, 0.50, 0.20)


class Palace:
    """Adds itself to Crete in a few steps."""

    def __init__(self, parent: Entity) -> None:
        self.parent = parent
        self.random = random.Random(52)
        self.steps = [self._add_wings, self._add_middle, self._add_porch, self._add_door, self._add_furniture]

    def _show(self, stone: MeshBuilder | None = None, paint: MeshBuilder | None = None, columns: MeshBuilder | None = None) -> None:
        for mesh, shader in ((stone, stone_shader), (paint, plain_shader), (columns, column_shader)):
            if mesh and mesh.vertices:
                part = Entity(parent=self.parent, model=mesh.build(), shader=shader, double_sided=True)
                if shader is not stone_shader:
                    part.set_shader_input("shine", 0.05)

    @staticmethod
    def add_step(mesh: MeshBuilder, foot: Vec3, size: Vec3) -> None:
        """A low block of stone. foot: the middle of its lower side."""
        add_box(mesh, foot + Vec3(0, size.y / 2, 0), size, GYPSUM)

    # --- The parts of the building ---

    def _add_floor(
        self, stone: MeshBuilder, paint: MeshBuilder, area: tuple[float, float, float, float], low: float, height: float,
        is_plastered: bool, windows: int = 0, side_windows: int = 0,
    ) -> None:
        """One floor of a house with a flat roof. area: from x to x, and from the near y to the far one. low: above the yard."""
        left, right, near, far = area
        foot = HILL + low
        faces = (
            (Vec3(left, foot, -near), RIGHT, right - left, NEAR_WAY, windows),
            (Vec3(right, foot, -near), Vec3(0, 0, 1), near - far, RIGHT, side_windows),
        )
        for corner, along, length, normal, count in faces:
            if is_plastered:
                add_quad(stone, [corner, corner + along * length, corner + along * length + UP * height, corner + UP * height], normal, PLASTER)
                for up, thick in ((0.10, 0.20), (height - 0.09, 0.18)):
                    middle = corner + along * length / 2 + UP * up
                    add_box(paint, middle, _size(along, length + 0.04, thick, 0.10), DARK_RED)
            else:
                add_blocks(stone, self.random, corner, along, length, height, normal)
            for i in range(count):
                self._add_window(paint, corner + along * (length * (i + 0.5) / count) + UP * height * 0.36, along, normal, height * 0.42)
            self._add_cornice(paint, corner + UP * height, along, length, normal)
        top = foot + height + CORNICE
        for corner, along, length, normal in (  # what the player does not see still throws a shadow
            (Vec3(left, foot, -far), Vec3(0, 0, -1), near - far, -RIGHT), (Vec3(right, foot, -far), -RIGHT, right - left, -NEAR_WAY),
        ):
            add_quad(stone, [corner, corner + along * length, corner + along * length + UP * (height + CORNICE), corner + UP * (height + CORNICE)], normal, EARTH)
        add_quad(stone, [Vec3(left, top, -near), Vec3(right, top, -near), Vec3(right, top, -far), Vec3(left, top, -far)], UP, EARTH)
        for start, end in (((left, near), (right, near)), ((right, near), (right, far))):  # a low edge of the roof
            middle = Vec3((start[0] + end[0]) / 2, top + 0.09, -(start[1] + end[1]) / 2)
            add_box(stone, middle, Vec3(abs(end[0] - start[0]) + 0.24, 0.18, abs(end[1] - start[1]) + 0.24), GYPSUM)

    @staticmethod
    def _add_cornice(paint: MeshBuilder, corner: Vec3, along: Vec3, length: float, normal: Vec3) -> None:
        """The ends of round beams between two painted boards."""
        middle = corner + along * length / 2
        add_box(paint, middle + UP * CORNICE / 2, _size(along, length + 0.10, CORNICE, 0.12), CREAM)
        for up, tint in ((0.045, RED), (CORNICE - 0.045, BLUE)):
            add_box(paint, middle + UP * up, _size(along, length + 0.20, 0.09, 0.24), tint)
        wall = Painting(paint, corner + normal * 0.05, along, normal)
        count = round(length / 0.36)
        for i in range(count):
            x = length * (i + 0.5) / count
            wall.oval((x, CORNICE / 2), 0.23, 0.23, BLACK, 14)
        wall.next_layer()
        for i in range(count):
            wall.oval((length * (i + 0.5) / count, CORNICE / 2), 0.16, 0.16, BLUE if i % 2 else OCHRE, 12)

    @staticmethod
    def _add_window(paint: MeshBuilder, sill: Vec3, along: Vec3, normal: Vec3, height: float) -> None:
        """sill: the middle of its lower edge."""
        wide = 0.95
        dark = [sill + along * side * wide / 2 + UP * up + normal * 0.02 for side, up in ((-1, 0), (1, 0), (1, height), (-1, height))]
        add_quad(paint, dark, normal, (0.16, 0.11, 0.10))
        for side in (-0.5, 0, 0.5):
            add_box(paint, sill + along * side * wide + UP * height / 2, _size(along, 0.11 if side else 0.07, height + 0.12, 0.14), RED)
        for up in (0, height * 0.55, height):
            add_box(paint, sill + UP * up, _size(along, wide + 0.12, 0.10 if up in (0, height) else 0.07, 0.15), RED)

    def _add_roof_horns(self, stone: MeshBuilder, start: Vec3, along: Vec3, length: float, size: float) -> None:
        count = max(round(length / (size * 1.55)), 1)
        for i in range(count):
            add_horns(stone, start + along * (length * (i + 0.5) / count), size, size * 0.85, 0.20, along)

    # --- Steps ---

    def _add_wings(self) -> None:
        """At both sides of the porch: one floor with a terrace on it, and farther back the second."""
        stone, paint = MeshBuilder(), MeshBuilder()
        porch_from, porch_to = PORCH[0], PORCH[0] + PORCH[2]
        roof = HILL + FIRST + CORNICE + 0.18
        for left, right, back in ((PALACE_FROM, porch_from, 9.0), (porch_to, PALACE_TO, 8.0)):
            self._add_floor(stone, paint, (left, right, PALACE_FRONT, BACK), 0, FIRST, is_plastered=False, windows=2, side_windows=3)
            self._add_floor(stone, paint, (left, right, back, BACK), FIRST + CORNICE, SECOND, is_plastered=True, windows=3, side_windows=2)
            self._add_roof_horns(stone, Vec3(left, roof, -PALACE_FRONT), RIGHT, right - left, 0.95)
            self._add_roof_horns(stone, Vec3(left, roof + SECOND + CORNICE, -back), RIGHT, right - left, 0.85)
        self._show(stone, paint)

    def _add_middle(self) -> None:
        """Above the porch: a room with an open side, and the highest roof with the biggest horns."""
        stone, paint, columns = MeshBuilder(), MeshBuilder(), MeshBuilder()
        left, right = PORCH[0], PORCH[0] + PORCH[2]
        low = FIRST + CORNICE
        foot = HILL + low
        inner = PALACE_FRONT - 1.4  # y of the wall behind the upper columns
        wall_left, wall_right = left + 1.2, right - 1.2
        for a, b in ((left, wall_left), (wall_right, right)):  # two piers
            self._add_floor(stone, paint, (a, b, PALACE_FRONT, inner), low, SECOND, is_plastered=True)
        self._add_floor(stone, paint, (wall_left, wall_right, inner, BACK), low, SECOND, is_plastered=True)
        add_quad(stone, [Vec3(left, foot, -PALACE_FRONT), Vec3(right, foot, -PALACE_FRONT), Vec3(right, foot, -inner), Vec3(left, foot, -inner)], UP, EARTH)
        wall = Painting(paint, Vec3(wall_left, foot, -inner), RIGHT, NEAR_WAY)
        length = wall_right - wall_left
        wall.band(0, length, 0.2, 0.75, OCHRE)
        for i in range(6):
            paint_shield(wall, length * (i + 0.5) / 6, 0.62, 1.5, CREAM if i % 2 else DARK_RED, self.random)
        for i in range(5):
            add_column(columns, Vec3(wall_left + length * i / 4, foot, -PALACE_FRONT + 0.35), SECOND, 0.17)
        self._add_cornice(paint, Vec3(wall_left, foot + SECOND, -PALACE_FRONT), RIGHT, length, NEAR_WAY)
        top = foot + SECOND + CORNICE
        add_quad(stone, [Vec3(wall_left, top, -PALACE_FRONT), Vec3(wall_right, top, -PALACE_FRONT), Vec3(wall_right, top, -inner), Vec3(wall_left, top, -inner)], UP, EARTH)
        add_quad(stone, [Vec3(wall_left, foot + SECOND, -PALACE_FRONT), Vec3(wall_right, foot + SECOND, -PALACE_FRONT), Vec3(wall_right, foot + SECOND, -inner), Vec3(wall_left, foot + SECOND, -inner)], -UP, EARTH)
        self._add_roof_horns(stone, Vec3(left, top, -PALACE_FRONT - 0.02), RIGHT, right - left, 1.0)
        self._add_floor(stone, paint, (DOOR_X - 2.8, DOOR_X + 2.8, 9.5, BACK + 1), low + SECOND + CORNICE, 1.9, is_plastered=True, windows=3, side_windows=2)
        add_horns(stone, Vec3(DOOR_X, top + 1.9 + CORNICE + 0.15, -9.4), 3.2, 2.1, 0.45, RIGHT)
        self._show(stone, paint, columns)

    def _add_porch(self) -> None:
        stone, paint, columns = MeshBuilder(), MeshBuilder(), MeshBuilder()
        x, y, width, depth = PORCH
        for left, right in ((x, DOOR_X - DOOR_WIDTH / 2), (DOOR_X + DOOR_WIDTH / 2, x + width)):
            corner = Vec3(left, HILL, -y)
            add_quad(stone, [corner, corner + RIGHT * (right - left), corner + RIGHT * (right - left) + UP * FIRST, corner + UP * FIRST], NEAR_WAY, PLASTER)
            wall = Painting(paint, corner, RIGHT, NEAR_WAY)
            wall.band(0, right - left, 0, 0.55, DARK_RED)
            wall.band(0, right - left, 2.45, 2.95, CREAM)
            wall.next_layer()
            wall.band(0, right - left, 0.55, 0.64, BLUE)
            for up in (2.42, 2.93):
                wall.band(0, right - left, up, up + 0.06, RED)
            paint_spirals(wall, 0.05, right - left - 0.05, 2.70, 0.36, BLUE)
            for i in range(3):
                paint_shield(wall, (right - left) * (i + 0.5) / 3, 0.72, 1.55, DARK_RED if i % 2 else CREAM, self.random)
        add_blocks(stone, self.random, Vec3(x, HILL, -y - depth), Vec3(0, 0, 1), depth, FIRST, RIGHT)
        above = Vec3(DOOR_X - DOOR_WIDTH / 2, HILL + DOOR_HEIGHT, -y)
        add_quad(stone, [above, above + RIGHT * DOOR_WIDTH, above + RIGHT * DOOR_WIDTH + UP * (FIRST - DOOR_HEIGHT), above + UP * (FIRST - DOOR_HEIGHT)], NEAR_WAY, PLASTER)
        edge = HILL + FIRST
        add_quad(stone, [Vec3(x, edge, -y), Vec3(x + width, edge, -y), Vec3(x + width, edge, -y - depth), Vec3(x, edge, -y - depth)], -UP, EARTH)
        self._add_cornice(paint, Vec3(x, edge, -PALACE_FRONT), RIGHT, width, NEAR_WAY)
        for column_x, column_y in COLUMNS:
            add_column(columns, Vec3(column_x + 0.5, HILL, -(column_y + 0.5)), FIRST, 0.27)
        self._show(stone, paint, columns)

    def _add_door(self) -> None:
        """It stands open, and the light of the fires is seen inside."""
        paint, inside = MeshBuilder(), MeshBuilder()
        left, right, near = DOOR_X - DOOR_WIDTH / 2, DOOR_X + DOOR_WIDTH / 2, -PORCH[1]
        far, top = near + DOOR_DEPTH, HILL + DOOR_HEIGHT
        for x in (left, right):
            add_box(paint, Vec3(x, HILL + DOOR_HEIGHT / 2, near - 0.04), Vec3(0.22, DOOR_HEIGHT, 0.20), RED)
        add_box(paint, Vec3(DOOR_X, top + 0.10, near - 0.05), Vec3(DOOR_WIDTH + 0.5, 0.26, 0.24), RED)
        wall = Painting(paint, Vec3(left - 0.25, top + 0.10, near - 0.17), RIGHT, NEAR_WAY)
        for i in range(7):
            wall.oval(((DOOR_WIDTH + 0.5) * (i + 0.5) / 7, 0), 0.15, 0.15, CREAM, 14)
        light, dark = color.rgba(*GLOW, 1), color.rgba(*(part * 0.32 for part in GLOW), 1)
        for corners, tints in (
            ([Vec3(left, HILL, far), Vec3(right, HILL, far), Vec3(right, top, far), Vec3(left, top, far)], (light, light, dark, dark)),
            ([Vec3(left, HILL, near), Vec3(left, HILL, far), Vec3(left, top, far), Vec3(left, top, near)], (dark, light, dark, dark)),
            ([Vec3(right, HILL, far), Vec3(right, HILL, near), Vec3(right, top, near), Vec3(right, top, far)], (light, dark, dark, dark)),
            ([Vec3(left, HILL + 0.015, near), Vec3(right, HILL + 0.015, near), Vec3(right, HILL + 0.015, far), Vec3(left, HILL + 0.015, far)], (dark, dark, light, light)),
        ):
            inside.add(corners, [UP] * 4, tints, [0, 1, 2, 0, 2, 3])
        self._show(paint=paint)
        Entity(parent=self.parent, model=inside.build(), double_sided=True).hide(SUN_VIEW)  # it shines by itself

    def _add_furniture(self) -> None:
        for x, y in FIRES:
            add_brazier(self.parent, Vec3(x + 0.5, HILL, -(y + 0.5)), 1.15)
        jars = MeshBuilder()
        for x, y in JARS:
            add_jar(jars, Vec3(x + 0.5, HILL, -(y + 0.5)), self.random.uniform(1.9, 2.3))
        jar = Entity(parent=self.parent, model=jars.build(), shader=plain_shader, double_sided=True)
        jar.set_shader_input("shine", 0.06)


def _size(along: Vec3, length: float, height: float, thick: float) -> Vec3:
    return Vec3(length, height, thick) if along.x else Vec3(thick, height, length)

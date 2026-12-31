import random
from math import floor, pi, sin

from ursina import Entity, Vec3, clamp, color, time

from client.world.cleanup import set_enabled
from client.world.jars import add_jar, show_jars
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.pieces import CLAY, RgbColor, add_box, add_rock, add_sheet, add_stick
from client.world.shaders import stone_shader, wood_shader
from client.world.shapes import is_hidden_behind
from client.world.terrain import smooth_noise
from shared.world import HOUSE

FADED_OPACITY = 0.3
PLASTER = (0.98, 0.90, 0.76)
WOOD = (0.66, 0.58, 0.48)

# The house is built around its own middle: x to the right, z backward (away from the door).
WIDTH, DEPTH = 3.4, 3.0
WALL = 2.0  # height
RIDGE = 2.95  # height of the roof's top
OVERHANG = 0.24
WINDOW = (0.90, 1.22)  # its middle: to the right and up
TILE_WIDTH, TILE_ROWS = 0.17, 10


class House(Entity):
    """Aithra's home: plastered walls on a stone base, a clay roof and jars by the door."""

    def __init__(self) -> None:
        x, y, width, height = HOUSE
        super().__init__(position=(x + width / 2, 0, -(y + height / 2) + 0.2))
        self.middle_tile = (x + (width - 1) / 2, y + (height - 1) / 2)
        self.random = random.Random(5)  # the same house for every player
        self.opacity = 1.0

        stone, wood = MeshBuilder(), MeshBuilder()
        self._add_walls(stone)
        self._add_base(stone)
        self._add_roof(stone, wood)
        self._add_door_and_window(wood)
        self._add_jars()
        self.parts = [
            Entity(parent=self, model=stone.build(), shader=stone_shader, double_sided=True),
            Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True),
        ]
        self.parts[1].set_shader_input("grain_size", 0.6)
        x, y = WINDOW
        self.window = Entity(  # the light of a lamp inside
            parent=self, model="quad", position=(x, y, -DEPTH / 2 - 0.068), scale=(0.41, 0.47), enabled=False,
        )
        self.window.hide(SUN_VIEW)

    def refresh(self, player_position: tuple[float, float] | None, lamps: float) -> None:
        """Turn see-through when the house would hide the local player. lamps: how bright the window is."""
        hides_player = player_position is not None and is_hidden_behind(
            self.middle_tile, player_position, half_width=3.2, nearest=0.8, farthest=8.0
        )
        wanted = FADED_OPACITY if hides_player else 1.0
        if self.opacity != wanted:
            change = time.dt * 4
            self.opacity += clamp(wanted - self.opacity, -change, change)
            for part in self.parts:
                part.alpha = self.opacity
        set_enabled(self.window, lamps > 0)
        if self.window.enabled:
            self.window.color = color.rgba(1.0, 0.68, 0.28, lamps * self.opacity)

    def _add_walls(self, mesh: MeshBuilder) -> None:
        def tint(u: float, v: float) -> RgbColor:
            worn = 0.86 + 0.16 * smooth_noise(u * 7, v * 5, 4)
            dirt = 1 - 0.22 * max(0, 1 - v * 4)  # rain splashes the lower part
            return tuple(part * worn * dirt for part in PLASTER)

        for side in (-1, 1):  # front and back, then left and right
            def long_wall(u: float, v: float) -> Vec3:
                uneven = 0.05 * smooth_noise(u * 6, v * 4, 8 + side)
                return Vec3((u - 0.5) * WIDTH, v * WALL, side * (DEPTH / 2 + uneven))

            def end_wall(u: float, v: float) -> Vec3:
                top = WALL + (RIDGE - WALL) * (1 - abs(u - 0.5) * 2)
                uneven = 0.05 * smooth_noise(u * 6, v * 4, 18 + side)
                return Vec3(side * (WIDTH / 2 + uneven), v * top, (u - 0.5) * DEPTH)

            add_sheet(mesh, long_wall, 20, 12, Vec3(0, 0, side), tint)
            add_sheet(mesh, end_wall, 20, 14, Vec3(side, 0, 0), tint)

    def _add_base(self, mesh: MeshBuilder) -> None:
        """A row of field stones along the bottom of the walls."""
        rng = self.random
        for side in (-1, 1):
            for length, place in (
                (WIDTH, lambda t: Vec3(t, 0, side * (DEPTH / 2 + 0.02))),
                (DEPTH, lambda t: Vec3(side * (WIDTH / 2 + 0.02), 0, t)),
            ):
                t = -length / 2
                while t < length / 2 + 0.05:
                    spot = place(t)
                    is_door = side == -1 and length == WIDTH and abs(spot.x + 0.45) < 0.42
                    if not is_door:
                        for level in (0.08, 0.26):
                            shift = Vec3(rng.uniform(-0.04, 0.04), level, rng.uniform(-0.04, 0.04))
                            add_rock(mesh, rng, spot + shift, rng.uniform(0.13, 0.17), sides=9)
                    t += rng.uniform(0.17, 0.23)

    def _add_roof(self, stone: MeshBuilder, wood: MeshBuilder) -> None:
        half_length = WIDTH / 2 + OVERHANG
        columns = round(2 * half_length / TILE_WIDTH)
        run = DEPTH / 2 + OVERHANG
        drop = (RIDGE - WALL) / (DEPTH / 2) * run

        def tint(u: float, v: float) -> RgbColor:
            tile, row = floor(u * columns), floor(v * TILE_ROWS - 0.01)
            shade = 0.72 + 0.36 * self._chance(tile, row)
            joint = 0.75 if (v * TILE_ROWS) % 1 > 0.88 else 1.0
            return tuple(part * shade * joint for part in CLAY)

        for side in (-1, 1):
            def surface(u: float, v: float) -> Vec3:
                round_tile = abs(sin(pi * u * columns)) ** 0.7 * 0.055
                overlap = 0.03 * ((v * TILE_ROWS) % 1)
                sag = -0.03 * sin(pi * u)  # old roofs bend a little
                height = RIDGE + 0.05 - drop * v + round_tile + overlap + sag
                return Vec3((u - 0.5) * 2 * half_length, height, side * run * v)

            add_sheet(stone, surface, columns * 6, TILE_ROWS * 4, Vec3(0, 1, side * 0.5), tint)
            for end in (-1, 1):  # boards along the slanted edges
                x = end * (half_length - 0.02)
                add_stick(
                    wood, [Vec3(x, RIDGE - 0.02, 0), Vec3(x, RIDGE - drop - 0.02, side * run)],
                    [0.05, 0.05], WOOD, 6,
                )
        ridge = [Vec3((i / 6 - 0.5) * 2 * half_length, RIDGE + 0.09 - 0.03 * sin(pi * i / 6), 0) for i in range(7)]
        add_stick(stone, ridge, [0.085] * 7, tuple(part * 0.9 for part in CLAY), 10)

    def _add_door_and_window(self, mesh: MeshBuilder) -> None:
        front = -DEPTH / 2 - 0.05
        dark = (0.40, 0.32, 0.25)
        for i in range(5):
            shade = 0.85 + 0.25 * self._chance(i, 3)
            add_box(
                mesh, Vec3(-0.45 + (i - 2) * 0.145, 0.82, front), Vec3(0.138, 1.64, 0.07),
                tuple(part * shade for part in WOOD),
            )
        for height in (0.35, 1.30):
            add_box(mesh, Vec3(-0.45, height, front - 0.045), Vec3(0.66, 0.09, 0.03), dark)
        for x in (-0.87, -0.03):
            add_box(mesh, Vec3(x, 0.84, front), Vec3(0.10, 1.70, 0.12), dark)
        add_box(mesh, Vec3(-0.45, 1.74, front - 0.01), Vec3(1.10, 0.13, 0.15), dark)

        # The window: a dark opening between two open shutters.
        add_box(mesh, Vec3(*WINDOW, front + 0.01), Vec3(0.42, 0.48, 0.05), (0.13, 0.10, 0.08))
        for x in (0.57, 1.23):
            add_box(mesh, Vec3(x, 1.22, front - 0.02), Vec3(0.22, 0.52, 0.04), (0.36, 0.52, 0.58))
        for y in (0.94, 1.50):
            add_box(mesh, Vec3(0.90, y, front - 0.01), Vec3(0.52, 0.07, 0.10), dark)

        # The ends of the roof beams.
        for i in range(6):
            x = (i - 2.5) * 0.62
            add_box(mesh, Vec3(x, WALL - 0.13, front - 0.06), Vec3(0.09, 0.10, 0.22), dark)

    def _add_jars(self) -> None:
        mesh = MeshBuilder()
        for x, z, size, kind in ((0.45, -1.80, 1.0, "amphora"), (0.88, -1.78, 0.75, "water"), (1.45, -1.80, 1.1, "amphora")):
            add_jar(mesh, Vec3(x, 0, z), size, kind, turn=0.4 + x)
        show_jars(self, mesh)

    @staticmethod
    def _chance(a: int, b: int) -> float:
        """Looks random, but is always the same for the same two numbers."""
        value = sin(a * 12.9898 + b * 78.233) * 43758.5453
        return value - floor(value)

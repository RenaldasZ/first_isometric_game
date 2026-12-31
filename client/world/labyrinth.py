"""The labyrinth: high walls of rough stone. It is dark there, and light comes only from torches and through the door."""
import random
from collections.abc import Iterator

from ursina import Entity, Vec3

from client.world.cleanup import destroy_all, set_enabled
from client.world.jars import add_jar, show_jars
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.minoan import BRONZE, UP, add_blocks, add_paving, add_quad
from client.world.pieces import RgbColor, add_box, add_rock, add_stick
from client.world.rocks import Rubble
from client.world.shaders import labyrinth_shader, plain_shader, stone_shader
from client.world.torch import WallTorch
from shared.labyrinth import DARK_HALL, PILLARS, WAY_OUT, is_wall
from shared.world import GRID_HEIGHT, GRID_WIDTH

HIGH = 2.6  # the same in shaders.py
ROWS_AT_ONCE = 8  # of the map; the walls are made in parts
ALONG_X, TOWARD_FAR = Vec3(1, 0, 0), Vec3(0, 0, 1)
STONE: RgbColor = (0.62, 0.55, 0.47)
FLOOR: RgbColor = (0.46, 0.41, 0.36)
LINTEL: RgbColor = (0.52, 0.47, 0.42)
CARVED: RgbColor = (0.23, 0.19, 0.16)
BLACK: RgbColor = (0.004, 0.004, 0.005)
BONE: RgbColor = (0.80, 0.74, 0.60)
DOOR_FAR, DOOR_NEAR, DOOR_HIGH = WAY_OUT[1] + 0.22, WAY_OUT[1] + 1.78, 2.15  # y of its two sides, and its height
KNOT = Vec3(1.45, 0.98, -WAY_OUT[1] - 0.05)  # where the thread is tied: a bronze ring in the wall by the door
SIGNS_EVERY = 5  # about so many walls have none before the next carved one


class Labyrinth(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(67)
        self.pillars: list[Entity] = []
        self.torches: list[WallTorch] = []
        self.rubble: dict[int, Rubble] = {}  # of the broken ones
        self._steps = [self._add_floor]
        for first in range(0, GRID_HEIGHT, ROWS_AT_ONCE):
            self._steps.append(lambda first=first: self._add_walls(range(first, min(first + ROWS_AT_ONCE, GRID_HEIGHT))))
        for first in range(0, GRID_WIDTH, ROWS_AT_ONCE):
            self._steps.append(lambda first=first: self._add_side_walls(range(first, min(first + ROWS_AT_ONCE, GRID_WIDTH))))
        self._steps += [self._add_pillars, self._add_torches, self._add_door, self._add_finds]

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Lower the walls in front of the player. place: the middle of the player."""
        self.setShaderInput("watched", place)

    def _show(self, mesh: MeshBuilder, shader, **inputs: float) -> Entity:
        part = Entity(parent=self, model=mesh.build(), shader=shader, double_sided=True)
        for name, value in inputs.items():
            part.set_shader_input(name, value)
        part.hide(SUN_VIEW)
        return part

    def _add_floor(self) -> None:
        floor, night = MeshBuilder(), MeshBuilder()
        for y in range(GRID_HEIGHT):
            for start, end in _runs(not is_wall(x, y) for x in range(GRID_WIDTH)):
                add_quad(floor, _on_floor(start, y, end - start, 1, -0.004), UP, tuple(part * 0.5 for part in FLOOR))
                add_paving(floor, self.random, (start, y, end - start, 1), lambda y: 0.0, FLOOR, size=(1.25, 1.0), gap=0.018)
        self._show(floor, stone_shader)
        add_quad(night, _on_floor(-60, -60, 160, 160, -0.05), UP, BLACK)
        Entity(parent=self, model=night.build(), double_sided=True).hide(SUN_VIEW)

    def _add_walls(self, rows: range) -> None:
        """Those that go from left to right. Both faces of each are made."""
        mesh = MeshBuilder()
        for y in rows:
            for other, normal, edge in ((y - 1, -TOWARD_FAR, y), (y + 1, TOWARD_FAR, y + 1)):
                for start, end in _runs(not is_wall(x, y) and is_wall(x, other) for x in range(GRID_WIDTH)):
                    self._add_wall(mesh, Vec3(start, 0, -edge), ALONG_X, end - start, normal)
        self._show(mesh, labyrinth_shader)

    def _add_side_walls(self, columns: range) -> None:
        mesh = MeshBuilder()
        for x in columns:
            for other, normal, edge in ((x - 1, ALONG_X, x), (x + 1, -ALONG_X, x + 1)):
                for start, end in _runs(not is_wall(x, y) and is_wall(other, y) for y in range(GRID_HEIGHT)):
                    if (x, start) != WAY_OUT or other > x:  # there is the door
                        self._add_wall(mesh, Vec3(edge, 0, -end), TOWARD_FAR, end - start, normal)
        self._show(mesh, labyrinth_shader)

    def _add_wall(self, mesh: MeshBuilder, corner: Vec3, along: Vec3, length: float, normal: Vec3) -> None:
        shade = self.random.uniform(0.88, 1.05)
        add_blocks(mesh, self.random, corner, along, length, HIGH, normal, tuple(part * shade for part in STONE), size=(1.05, 0.52))
        is_seen = normal.x > 0 or normal.z < 0
        if is_seen and length >= 4 and self.random.randrange(SIGNS_EVERY) == 0:
            _carve_axe(mesh, corner + along * self.random.uniform(1.2, length - 1.2) + UP * 1.45 + normal * 0.016, along, normal)

    def _add_pillars(self) -> None:
        for x, y in PILLARS:
            mesh = MeshBuilder()
            foot = Vec3(x + 0.5, 0, -y - 0.5)
            add_box(mesh, foot + UP * 0.10, Vec3(0.92, 0.20, 0.92), LINTEL)
            blocks = 5
            tall = (HIGH - 0.2) / blocks
            for i in range(blocks):
                wide, shade = self.random.uniform(0.64, 0.70), self.random.uniform(0.85, 1.05)
                add_box(mesh, foot + UP * (0.2 + tall * (i + 0.5)), Vec3(wide, tall - 0.02, wide), tuple(part * shade for part in STONE))
            self.pillars.append(self._show(mesh, labyrinth_shader))

    def _add_torches(self) -> None:
        """In the dark hall. Before the player comes there, they already burn."""
        x, y, _, _ = DARK_HALL
        self.torches = [
            WallTorch(self, Vec3(x + 0.07, 1.35, -y - 3.6), Vec3(1, 0, 0)), WallTorch(self, Vec3(x + 6.5, 1.35, -y - 0.07), Vec3(0, 0, -1)),
        ]

    def break_pillars(self, broken: set[int], is_old: bool) -> None:
        """Call it every frame. The Minotaur breaks them, and later they stand again. is_old: nobody saw how it happened."""
        for i, pillar in enumerate(self.pillars):
            set_enabled(pillar, i not in broken)
            if i in broken and i not in self.rubble:
                x, y = PILLARS[i]
                self.rubble[i] = Rubble(self, Vec3(x + 0.5, 0, -y - 0.5), HIGH, 40 + i, is_old)
            elif i in self.rubble and i not in broken:
                destroy_all(self.rubble.pop(i))
        for rubble in self.rubble.values():
            rubble.refresh()

    def _add_door(self) -> None:
        """Behind it is a short passage, where the evening light comes in from the yard."""
        stone, metal = MeshBuilder(), MeshBuilder()
        far, near, end = -float(WAY_OUT[1]), -float(WAY_OUT[1] + 2), -1.6
        for low, high in ((near, -DOOR_NEAR), (-DOOR_FAR, far)):
            add_quad(stone, [Vec3(1, 0, low), Vec3(1, 0, high), Vec3(1, HIGH, high), Vec3(1, HIGH, low)], ALONG_X, STONE)
        add_quad(stone, [Vec3(1, DOOR_HIGH, near), Vec3(1, DOOR_HIGH, far), Vec3(1, HIGH, far), Vec3(1, HIGH, near)], ALONG_X, STONE)
        for y in (DOOR_FAR, DOOR_NEAR):
            add_box(stone, Vec3(1.02, DOOR_HIGH / 2, -y), Vec3(0.18, DOOR_HIGH, 0.20), LINTEL)
        add_box(stone, Vec3(1.03, DOOR_HIGH + 0.13, -(DOOR_FAR + DOOR_NEAR) / 2), Vec3(0.22, 0.28, DOOR_NEAR - DOOR_FAR + 0.42), LINTEL)
        add_quad(stone, [Vec3(end, 0, -DOOR_FAR), Vec3(1, 0, -DOOR_FAR), Vec3(1, HIGH, -DOOR_FAR), Vec3(end, HIGH, -DOOR_FAR)], -TOWARD_FAR, STONE)
        add_quad(stone, [Vec3(end, 0, -DOOR_NEAR), Vec3(end, 0, -DOOR_FAR), Vec3(end, HIGH, -DOOR_FAR), Vec3(end, HIGH, -DOOR_NEAR)], ALONG_X, STONE)
        add_quad(stone, _on_floor(end, DOOR_FAR, 1 - end, DOOR_NEAR - DOOR_FAR, 0.004), UP, FLOOR)
        self._show(stone, labyrinth_shader)
        add_box(metal, KNOT + Vec3(0, 0.05, 0.03), Vec3(0.07, 0.07, 0.05), BRONZE)
        turn = [KNOT + way * 0.055 for way in (Vec3(0, 1, 0), Vec3(0.7, 0.7, 0), Vec3(1, 0, 0), Vec3(0.7, -0.7, 0), Vec3(0, -1, 0), Vec3(-0.7, -0.7, 0), Vec3(-1, 0, 0), Vec3(-0.7, 0.7, 0), Vec3(0, 1, 0))]
        for start, stop in zip(turn, turn[1:]):
            add_stick(metal, [start, stop], [0.010, 0.010], BRONZE, 6)
        self._show(metal, plain_shader, shine=0.4)

    def _add_finds(self) -> None:
        """At the end of blind ways: old jars, fallen stones, and bones. They help to tell one place from another."""
        clay, stone, bones = MeshBuilder(), MeshBuilder(), MeshBuilder()
        rng = self.random
        for i, (corner, inward) in enumerate(_blind_ends()):
            place = corner + inward * 0.34
            match i % 3:
                case 0:
                    add_jar(clay, place, rng.uniform(0.8, 1.05), "store", i)
                    add_jar(clay, place + Vec3(inward.x * 0.42, 0, 0.04), rng.uniform(0.55, 0.7), "water", i + 1)
                case 1:
                    for _ in range(9):
                        size = rng.uniform(0.05, 0.20)
                        add_rock(stone, rng, place + Vec3(inward.x * rng.uniform(-0.1, 0.6), size * 0.3, inward.z * rng.uniform(-0.1, 0.6)), size, 7)
                case 2:
                    self._add_bones(bones, place)
        show_jars(self, clay)
        self._show(stone, stone_shader)
        self._show(bones, plain_shader, shine=0.05)

    def _add_bones(self, mesh: MeshBuilder, place: Vec3) -> None:
        """Of cattle: long ones and ribs."""
        rng = self.random
        for _ in range(7):
            middle = place + Vec3(rng.uniform(-0.25, 0.35), 0.025, rng.uniform(-0.25, 0.25))
            way = Vec3(rng.uniform(-1, 1), 0, rng.uniform(-1, 1)).normalized() * rng.uniform(0.10, 0.19)
            add_stick(mesh, [middle - way, middle - way * 0.8, middle, middle + way * 0.8, middle + way], [0.020, 0.024, 0.012, 0.022, 0.018], BONE, 7)
        for i in range(5):
            foot = place + Vec3(0.10 * i - 0.1, 0.0, 0.12)
            add_stick(mesh, [foot, foot + Vec3(0.02, 0.12, -0.03), foot + Vec3(0.03, 0.17, -0.12), foot + Vec3(0.03, 0.13, -0.22)], [0.012, 0.012, 0.010, 0.006], BONE, 6)


def _runs(signs) -> Iterator[tuple[int, int]]:
    """Where a row of yes and no says yes: the beginning and the end of every such piece."""
    start = None
    for i, sign in enumerate((*signs, False)):
        if sign and start is None:
            start = i
        elif not sign and start is not None:
            yield start, i
            start = None


def _on_floor(x: float, y: float, width: float, depth: float, height: float) -> list[Vec3]:
    return [Vec3(x, height, -y - depth), Vec3(x + width, height, -y - depth), Vec3(x + width, height, -y), Vec3(x, height, -y)]


def _carve_axe(mesh: MeshBuilder, middle: Vec3, along: Vec3, normal: Vec3) -> None:
    """A double axe, the sign of this house: masons of Knossos really cut it into stones."""
    place = lambda x, y: middle + along * x + UP * y
    add_quad(mesh, [place(-0.018, -0.34), place(0.018, -0.34), place(0.018, 0.22), place(-0.018, 0.22)], normal, CARVED)
    for side in (-1, 1):
        add_quad(mesh, [place(side * 0.02, 0.04), place(side * 0.24, -0.06), place(side * 0.24, 0.20), place(side * 0.02, 0.10)], normal, CARVED)


def _blind_ends() -> Iterator[tuple[Vec3, Vec3]]:
    """The far corner of every blind way, and where the middle of the way is from there."""
    for x in range(1, GRID_WIDTH - 1, 3):
        for y in range(1, GRID_HEIGHT - 1, 3):
            if (x, y) == WAY_OUT or is_wall(x, y):
                continue
            closed = [is_wall(x - 1, y), is_wall(x + 2, y), is_wall(x, y - 1), is_wall(x, y + 2)]
            if sum(closed) == 3:
                at_right, at_near = not closed[0], not closed[2]
                yield Vec3(x + 2 * at_right, 0, -y - 2 * at_near), Vec3(-1 if at_right else 1, 0, 1 if at_near else -1)

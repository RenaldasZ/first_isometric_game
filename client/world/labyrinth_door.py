"""The door of the labyrinth: a grate of bronze. Behind it is a small room, where Daedalus works on a stone and a passage goes into the dark."""
import random

from ursina import Entity, Vec3

from client.world.meshes import MeshBuilder
from client.world.minoan import BRONZE, GYPSUM, UP, add_blocks, add_quad
from client.world.pieces import RgbColor, add_box, add_stick
from client.world.shaders import plain_shader, stone_shader, wood_shader
from shared.bull_yard import DAEDALUS_TILE, LABYRINTH_DOOR, YARD

FRONT = -float(YARD[1])  # z of the wall
LEFT, RIGHT, HEIGHT = LABYRINTH_DOOR[0] + 0.55, LABYRINTH_DOOR[0] + 2.72, 2.55
MIDDLE = (LEFT + RIGHT) / 2
WALL_THICK = 0.22
ROOM_LEFT, ROOM_DEPTH, ROOM_HEIGHT = LEFT - 1.15, 2.8, 2.9
PASSAGE = (1.35, 2.35)  # where it begins and ends in the left wall, from the front
BARS = 4  # in each of its two leaves
OPEN_ANGLE = 112  # degrees
STONE_TOP, STONE_SIZE = 0.91, Vec3(0.44, 0.46, 0.56)  # the one Daedalus cuts; see tools/daedalus_moves.py
STONE_AWAY = 0.50  # from him
ALONG_X, TOWARD_FAR = Vec3(1, 0, 0), Vec3(0, 0, 1)
SHADE: RgbColor = (0.42, 0.38, 0.34)  # stones where the evening sun does not come
BLACK: RgbColor = (0.012, 0.010, 0.012)
LINTEL: RgbColor = (0.50, 0.46, 0.43)
WOOD: RgbColor = (0.36, 0.24, 0.15)


class LabyrinthDoor(Entity):
    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent)
        self.random = random.Random(61)
        self._add_room()
        self._add_frame()
        self.leaf = self._add_grate()
        self._add_work()

    def _show(self, mesh: MeshBuilder, shader, **inputs: float) -> None:
        part = Entity(parent=self, model=mesh.build(), shader=shader, double_sided=True)
        for name, value in inputs.items():
            part.set_shader_input(name, value)

    def _add_room(self) -> None:
        stone, dark, rng = MeshBuilder(), MeshBuilder(), self.random
        back, inner = FRONT + ROOM_DEPTH, FRONT + WALL_THICK
        add_quad(stone, [Vec3(ROOM_LEFT, 0.004, FRONT), Vec3(RIGHT, 0.004, FRONT), Vec3(RIGHT, 0.004, back), Vec3(ROOM_LEFT, 0.004, back)], UP, SHADE)
        add_quad(stone, [Vec3(ROOM_LEFT, ROOM_HEIGHT, FRONT), Vec3(RIGHT, ROOM_HEIGHT, FRONT), Vec3(RIGHT, ROOM_HEIGHT, back), Vec3(ROOM_LEFT, ROOM_HEIGHT, back)], -UP, SHADE)
        add_blocks(stone, rng, Vec3(ROOM_LEFT, 0, back), ALONG_X, RIGHT - ROOM_LEFT, ROOM_HEIGHT, -TOWARD_FAR, SHADE)
        add_blocks(stone, rng, Vec3(RIGHT, 0, FRONT), TOWARD_FAR, ROOM_DEPTH, ROOM_HEIGHT, -ALONG_X, SHADE)
        for start, end in ((0.0, PASSAGE[0]), (PASSAGE[1], ROOM_DEPTH)):
            add_blocks(stone, rng, Vec3(ROOM_LEFT, 0, FRONT + start), TOWARD_FAR, end - start, ROOM_HEIGHT, ALONG_X, SHADE)
        start, end = (FRONT + part for part in PASSAGE)
        add_quad(dark, [Vec3(ROOM_LEFT, 0, start), Vec3(ROOM_LEFT, 0, end), Vec3(ROOM_LEFT, ROOM_HEIGHT, end), Vec3(ROOM_LEFT, ROOM_HEIGHT, start)], ALONG_X, BLACK)
        # The wall is thick: its cut is seen beside the bars.
        add_quad(stone, [Vec3(LEFT, 0, FRONT), Vec3(LEFT, 0, inner), Vec3(LEFT, HEIGHT, inner), Vec3(LEFT, HEIGHT, FRONT)], ALONG_X, GYPSUM)
        add_quad(stone, [Vec3(LEFT, HEIGHT, FRONT), Vec3(RIGHT, HEIGHT, FRONT), Vec3(RIGHT, HEIGHT, inner), Vec3(LEFT, HEIGHT, inner)], -UP, GYPSUM)
        self._show(stone, stone_shader)
        self._show(dark, plain_shader, shine=0.0)

    def _add_frame(self) -> None:
        """Rough and gray: nobody has painted this door."""
        stone = MeshBuilder()
        for x in (LEFT - 0.07, RIGHT + 0.07):
            add_box(stone, Vec3(x, HEIGHT / 2, FRONT - 0.05), Vec3(0.15, HEIGHT, 0.20), LINTEL)
        add_box(stone, Vec3(MIDDLE, HEIGHT + 0.15, FRONT - 0.07), Vec3(RIGHT - LEFT + 0.30, 0.30, 0.26), LINTEL)
        add_box(stone, Vec3(MIDDLE, 0.03, FRONT - 0.06), Vec3(RIGHT - LEFT, 0.06, 0.28), LINTEL)
        self._show(stone, stone_shader)

    def _add_grate(self) -> Entity:
        """Two leaves of bars. Returns the left one, which can be opened."""
        wide = (RIGHT - LEFT) / 2
        leaves = []
        for hinge, side in ((LEFT, 1), (RIGHT, -1)):
            metal = MeshBuilder()
            for i in range(BARS):
                x = side * wide * (i + 0.5) / BARS
                add_stick(metal, [Vec3(x, 0.05, 0), Vec3(x, HEIGHT - 0.02, 0)], [0.016, 0.016], BRONZE, 10)
            for up in (0.28, 1.22, HEIGHT - 0.10):
                add_box(metal, Vec3(side * wide / 2, up, 0), Vec3(wide, 0.055, 0.022), BRONZE)
                for i in range(BARS):
                    add_box(metal, Vec3(side * wide * (i + 0.5) / BARS, up, -0.016), Vec3(0.050, 0.072, 0.022), (0.66, 0.47, 0.23))
            leaf = Entity(parent=self, model=metal.build(), shader=plain_shader, double_sided=True, position=(hinge, 0, FRONT - 0.04))
            leaf.set_shader_input("shine", 0.45)
            leaves.append(leaf)
        return leaves[0]

    def show_open(self, is_open: bool) -> None:
        """The left leaf stands away from the room, beside the passage."""
        self.leaf.rotation_y = OPEN_ANGLE if is_open else 0

    def _add_work(self) -> None:
        """A block of stone on beams, half of it already smooth, and chips on the floor."""
        stone, wood, rng = MeshBuilder(), MeshBuilder(), self.random
        middle = Vec3(DAEDALUS_TILE[0] + 0.5 + STONE_AWAY, 0, -(DAEDALUS_TILE[1] + 0.5))
        low = STONE_TOP - STONE_SIZE.y
        add_box(stone, middle + UP * (low + STONE_SIZE.y / 2), STONE_SIZE, (0.80, 0.75, 0.67))
        for side in (-1, 1):
            add_box(wood, middle + Vec3(0, low - 0.06, side * 0.17), Vec3(0.56, 0.12, 0.12), WOOD)
            for end in (-1, 1):
                add_box(wood, middle + Vec3(end * 0.20, (low - 0.12) / 2, side * 0.17), Vec3(0.09, low - 0.12, 0.09), WOOD)
        for _ in range(38):
            size, light = rng.uniform(0.015, 0.05), rng.uniform(0.7, 0.95)
            place = middle + Vec3(rng.gauss(-0.05, 0.22), size * 0.35, rng.gauss(0, 0.20))
            if place.x < RIGHT - 0.05 and FRONT + 0.05 < place.z:
                add_box(stone, place, Vec3(size, size * 0.6, size * rng.uniform(0.6, 1.4)), (0.80 * light, 0.75 * light, 0.67 * light))
        self._show(stone, stone_shader)
        self._show(wood, wood_shader, grain_size=0.4)

"""The big rock over the meadow, with the cave in it, and the stone that can close the cave."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.world.forest_ground import forest_height
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder, smooth_normals
from client.world.pieces import RgbColor
from client.world.plants import FLOWER_COLORS, add_flower, add_leaves, leaf_entity
from client.world.rock_wall import ROCK, add_wall, inside_arch, roughness, steps
from client.world.shaders import stone_shader
from client.world.sprays import add_tuft, spray_entity
from client.world.terrain import smooth_noise
from client.world.undergrowth import MOSS, add_mossy_rock
from shared.forest import CAVE_X, DOOR_STONE, MEADOW, MEADOW_SIZE, ROCK_LINE, distance_to_paths, distance_to_stream, rock_foot

HEIGHT = 7.0  # tiles
FIRST_X, LAST_X = ROCK_LINE[0][0], 67.0
OPENING_HALF_WIDTH, OPENING_HEIGHT = 1.75, 4.2  # tiles
OPENING_DEPTH = 5.0
FACE_ROWS, TOP_ROWS = 46, 16
LEANS_BACK = 0.8  # tiles from the foot to the upper edge
FLOWERS, TUFTS = 420, 330
IVY: RgbColor = (0.24, 0.36, 0.14)
STONE_SIZE = Vec3(2.05, 2.30, 0.85)  # from its middle


def _ramp(part: float) -> float:
    part = min(max(part, 0), 1)
    return part * part * (3 - 2 * part)


def _foot(x: float) -> float:
    return rock_foot(min(x, ROCK_LINE[-1][0]))


def _height(x: float) -> float:
    """Of the upper edge."""
    hump = _ramp((x - FIRST_X) / 3.2) * _ramp((LAST_X - x) / 8)
    return HEIGHT * hump * (0.82 + 0.36 * smooth_noise(x * 0.4, 5.0, 14))


def _back(x: float) -> float:
    """The y where the rock goes down to the ground again, before the stream."""
    return min(3.4 - 0.583 * (x - 38), _foot(x) - 2)


def rock_top(x: float, part: float) -> Vec3:
    """A place on top of it. part: 0 = over the meadow, 1 = far behind."""
    first = _foot(x) - LEANS_BACK - 0.5
    y = first + (_back(x) - first) * part
    hills = 1 + 0.10 * part + 0.16 * (smooth_noise(x * 0.5, y * 0.5, 15) - 0.5)
    return Vec3(x, _height(x) * hills * (1 - _ramp((part - 0.55) / 0.45)) - 0.15 * part, -y)


def add_rock_with_cave(parent: Entity) -> None:
    def point(x: float, row: int) -> Vec3:
        if row >= FACE_ROWS:
            return rock_top(x, ((row - FACE_ROWS + 1) / TOP_ROWS) ** 1.3)
        up = row / (FACE_ROWS - 1)
        height = _height(x) * up
        inward = LEANS_BACK * up + 0.8 * roughness(x, height) * min(up * 4 + 0.35, 1)
        inward += 0.55 * _ramp((up - 0.86) / 0.14)  # the upper edge is round
        inward += OPENING_DEPTH * inside_arch(x - CAVE_X, height, OPENING_HALF_WIDTH, OPENING_HEIGHT)
        return Vec3(x, height - (0.12 if not row else 0), -(_foot(x) - inward))

    def tint(x: float, row: int, place: Vec3, normal: Vec3) -> RgbColor:
        shade = 0.72 + 0.42 * smooth_noise(x * 0.9, place.y * 1.6, 16)
        shade *= 0.75 + 0.25 * smooth_noise(x * 3.1, place.y * 0.35, 17)  # rain has left dark stripes
        if row < FACE_ROWS:
            deep = inside_arch(x - CAVE_X, place.y, OPENING_HALF_WIDTH, OPENING_HEIGHT)
            shade *= (1 - deep) ** 3
        moss = min(max((normal.y - 0.35) * 1.9 + (smooth_noise(x * 1.3, place.z * 1.3 + place.y, 18) - 0.5) * 0.9, 0), 0.9)
        return tuple((rock + (green - rock) * moss) * shade for rock, green in zip(ROCK, MOSS))

    near = OPENING_HALF_WIDTH + 0.4
    columns = steps([(FIRST_X, 0.25), (CAVE_X - near, 0.11), (CAVE_X + near, 0.25), (57.0, 0.5), (LAST_X, 1)])
    add_wall(parent, columns, FACE_ROWS + TOP_ROWS, point, tint)
    _add_rubble(parent)
    _add_ivy(parent)


def _add_rubble(parent: Entity) -> None:
    """What has fallen from the rock lies along its foot."""
    rng, rocks = random.Random(17), MeshBuilder()
    for _ in range(90):
        x = rng.uniform(FIRST_X + 0.4, 58)
        if abs(x - CAVE_X) > OPENING_HALF_WIDTH + 0.15:
            size = 0.06 + 0.32 * rng.random() ** 3
            add_mossy_rock(rocks, rng, Vec3(x, size * 0.3, -(_foot(x) + rng.uniform(-0.25, 0.30))), size, 10)
    Entity(parent=parent, model=rocks.build(), shader=stone_shader)


def _add_ivy(parent: Entity) -> None:
    """It hangs from the upper edge in stripes of different length."""
    rng, mesh = random.Random(18), MeshBuilder()
    for _ in range(34):
        x = rng.uniform(FIRST_X + 2.5, 57)
        top, length = _height(x), rng.uniform(0.8, 3.0)
        if abs(x - CAVE_X) < OPENING_HALF_WIDTH + 0.6:
            length = min(length, top - OPENING_HEIGHT - 0.1)
        spots = []
        for _ in range(int(130 * length)):
            down = rng.random() ** 1.4 * length
            wide = 0.42 * (1 - 0.7 * down / length)
            height = top - down
            inward = LEANS_BACK * height / top + 0.8 * roughness(x, height) - 0.10
            spots.append(Vec3(x + rng.gauss(0, wide), height + 0.05, -(_foot(x) - inward) - rng.uniform(0, 0.16)))
        middle = Vec3(x, top - length * 0.4, -(_foot(x) - 1.6))
        add_leaves(mesh, rng, spots, middle, IVY, length=(0.07, 0.12), width=(0.035, 0.06), rise=-0.8, sway=0.25)
    leaf_entity(parent, mesh)


def add_meadow_flowers(parent: Entity) -> None:
    rng, mesh, planted = random.Random(19), MeshBuilder(), 0
    while planted < FLOWERS:
        group_x, group_y = (middle + rng.gauss(0, MEADOW_SIZE * 0.5) for middle in MEADOW)
        petal = rng.choice(FLOWER_COLORS)
        for _ in range(rng.randint(3, 9)):
            x, y = group_x + rng.gauss(0, 0.45), group_y + rng.gauss(0, 0.45)
            planted += 1
            if y > rock_foot(x) + 0.4 and distance_to_paths(x, y) > 1.3:
                add_flower(mesh, rng, Vec3(x, rng.uniform(0.13, 0.24), -y), petal)
    leaf_entity(parent, mesh).hide(SUN_VIEW)  # too small for a visible shadow
    tufts = MeshBuilder()
    for _ in range(TUFTS):
        x, y = (middle + rng.gauss(0, MEADOW_SIZE * 0.42) for middle in MEADOW)
        if y > rock_foot(x) + 0.5 and distance_to_paths(x, y) > 1.2 and distance_to_stream(x, y) > 1.2:
            kind = rng.choices(("grass", "daisies", "poppies", "lavender", "asphodel"), (6, 3, 2, 2, 1))[0]
            add_tuft(tufts, rng, Vec3(x, forest_height(x, -y) - 0.02, -y), rng.uniform(0.32, 0.55), kind)
    spray_entity(parent, tufts, has_shadow=False)


def make_door_stone():
    """A thick round slab, broken and worn at the edges."""
    rings, sides = 44, 72
    vertices, triangles, colors = [], [], []
    for i in range(rings + 1):
        up = pi * i / rings
        for j in range(sides):
            around = 2 * pi * j / sides
            # The poles of this ball are its flat sides.
            way = Vec3(sin(up) * cos(around), sin(up) * sin(around), cos(up))
            flat = (abs(way.x) ** 2.3 + abs(way.y) ** 2.3 + abs(way.z) ** 2.3) ** (-1 / 2.3)
            bumps = 0.93 + 0.16 * (smooth_noise(way.x * 2.2 + 9, way.y * 2.2 + way.z * 1.4 + 9, 21) - 0.5)
            bumps += 0.05 * (smooth_noise(way.x * 7 + 30, way.y * 7 - way.z * 5 + 30, 22) - 0.5)
            vertices.append(Vec3(way.x * STONE_SIZE.x, way.y * STONE_SIZE.y, way.z * STONE_SIZE.z) * flat ** 0.6 * bumps)
    for i in range(rings):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            triangles += [a, a + sides, b, b, a + sides, b + sides]
    normals = smooth_normals(vertices, triangles)
    for place, normal in zip(vertices, normals):
        shade = 0.80 + 0.35 * smooth_noise(place.x * 1.7 + 5, place.y * 1.7 + 5, 23)
        moss = min(max(normal.y * 1.1 - 0.25 + 0.7 * (smooth_noise(place.x * 2 + 7, place.y * 2 + 7, 24) - 0.5), 0), 0.8)
        colors.append(color.rgba(*((r * 1.12 + (g - r * 1.12) * moss) * shade for r, g in zip(ROCK, MOSS)), 1))
    mesh = MeshBuilder()
    mesh.add(vertices, normals, colors, triangles)
    return mesh.build()


class DoorStone(Entity):
    """Only a giant could move it. It closes the cave, or leans on the rock beside the opening."""

    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent, model=make_door_stone(), shader=stone_shader)
        self._is_open: bool | None = None
        self.show_open(False)

    def show_open(self, is_open: bool) -> None:
        if is_open == self._is_open:
            return
        self._is_open = is_open
        if is_open:
            x = DOOR_STONE[0] + DOOR_STONE[2] / 2
            self.position, self.rotation = Vec3(x, STONE_SIZE.y - 0.22, -(DOOR_STONE[1] + 0.12)), Vec3(13, -16, 14)
        else:
            self.position, self.rotation = Vec3(CAVE_X + 0.15, STONE_SIZE.y - 0.25, -(_foot(CAVE_X) - 0.75)), Vec3(5, 0, 0)

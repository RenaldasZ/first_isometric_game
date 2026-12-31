import random
from math import cos, hypot, pi, sin

from ursina import Entity, Vec3

from client.world.jars import add_jar, show_jars
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_sheet, add_stick
from client.world.plants import leaf_entity
from client.world.shaders import stone_shader, wood_shader
from client.world.shapes import to_3d
from client.world.terrain import smooth_noise
from client.world.vegetables import RIPE_ROW, add_cabbage, add_leaf
from shared.world import GARDEN_BEDS, GARDEN_JAR, VEGETABLES, Area

SOIL = (0.50, 0.36, 0.26)
STICK = (0.58, 0.50, 0.41)
BEAN_LEAF, BEAN_POD, BEAN_FLOWER = (0.38, 0.52, 0.32), (0.46, 0.62, 0.26), (0.92, 0.90, 0.84)


class Garden(Entity):
    """Beds of dark soil with cabbages, onions and beans, and a woven fence behind them.

    The ripe vegetables for Aithra are not here: see client/scenes/garden_work.py.
    """

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(12)  # the same garden for every player
        soil, sticks, leaves = MeshBuilder(), MeshBuilder(), MeshBuilder()
        far_bed, near_bed = GARDEN_BEDS
        for bed in GARDEN_BEDS:
            self._add_bed(soil, bed)
        self._plant_beans(leaves, far_bed)
        self._plant_low(leaves, near_bed)
        self._add_fence(sticks)
        jars = MeshBuilder()
        add_jar(jars, to_3d(*GARDEN_JAR), 0.9, "water")  # for the plants
        show_jars(self, jars)
        Entity(parent=self, model=soil.build(), shader=stone_shader, double_sided=True)
        wood = Entity(parent=self, model=sticks.build(), shader=wood_shader, double_sided=True)
        wood.set_shader_input("grain_size", 0.3)
        leaf_entity(self, leaves)

    @staticmethod
    def _add_bed(mesh: MeshBuilder, bed: Area) -> None:
        x, y, width, depth = bed

        def surface(u: float, v: float) -> Vec3:
            edge = min(u * width, (1 - u) * width, v * depth, (1 - v) * depth)
            high = min(max(edge / 0.22, 0), 1) * 0.13 - 0.02
            lumps = 0.07 * smooth_noise(u * width * 7, v * depth * 7, 3)
            return Vec3(x + u * width, high + lumps * min(max(edge / 0.2, 0), 1), -(y + v * depth))

        def tint(u: float, v: float) -> RgbColor:
            shade = 0.75 + 0.45 * smooth_noise(u * width * 9, v * depth * 9, 5)
            return tuple(part * shade for part in SOIL)

        add_sheet(mesh, surface, width * 12, depth * 12, Vec3(0, 1, 0), tint)

    def _plant_beans(self, leaves: MeshBuilder, bed: Area) -> None:
        """Broad beans: they stand upright. The beans that climb up poles came from America much later."""
        rng = self.random
        x, y, width, _ = bed
        for i in range(width * 3):
            for row in (0.24, 0.56):
                foot = Vec3(x + 0.17 + i / 3 + rng.uniform(-0.04, 0.04), 0.10, -(y + row) + rng.uniform(-0.04, 0.04))
                if _is_taken(foot):
                    continue
                for _ in range(3):
                    top = foot + Vec3(rng.gauss(0, 0.07), rng.uniform(0.50, 0.68), rng.gauss(0, 0.07))
                    _add_bean_stem(leaves, rng, foot, top)

    def _plant_low(self, leaves: MeshBuilder, bed: Area) -> None:
        """Cabbages in one half of the bed, onions in the other."""
        rng = self.random
        x, y, width, _ = bed
        for i in range(width):
            for row in (0.28, 0.72):
                center = Vec3(x + 0.27 + i * 0.5, 0.13, -(y + row))
                if _is_taken(center):
                    continue
                add_cabbage(leaves, rng, center, rng.uniform(0.13, 0.17))
        for i in range(width * 3):
            for row in (0.22, 0.5, 0.78):
                root = Vec3(x + width / 2 + 0.12 + i * 0.16, 0.12, -(y + row) + rng.uniform(-0.02, 0.02))
                if _is_taken(root):
                    continue
                for _ in range(5):
                    lean = Vec3(rng.gauss(0, 0.05), rng.uniform(0.18, 0.28), rng.gauss(0, 0.05))
                    side = Vec3(0.009, 0, 0.009)
                    add_leaf(leaves, [root - side, root + side, root + lean], (0.42, 0.58, 0.30), 0.3)

    def _add_fence(self, mesh: MeshBuilder) -> None:
        """Thin branches woven between stakes, along the two far sides."""
        rng = self.random
        x, y, width, _ = GARDEN_BEDS[0]
        end_y = GARDEN_BEDS[-1][1] + GARDEN_BEDS[-1][3]
        corner = Vec3(x - 0.08, 0, -(y - 0.08))
        for way, length in ((Vec3(1, 0, 0), width + 0.16), (Vec3(0, 0, -1), end_y - y + 0.16)):
            aside = Vec3(way.z, 0, way.x)
            stakes = round(length / 0.4)
            for i in range(stakes + 1):
                foot = corner + way * (length * i / stakes)
                add_stick(mesh, [foot, foot + Vec3(0, rng.uniform(0.50, 0.58), 0)], [0.024, 0.018], STICK, 6)
            for level in range(7):
                points = [
                    corner + way * (length * i / (stakes * 2))
                    + aside * (0.028 * sin(pi * i / 2 + pi / 2 + pi * level))
                    + Vec3(0, 0.07 + level * 0.06 + rng.uniform(-0.008, 0.008), 0)
                    for i in range(stakes * 2 + 1)
                ]
                shade = rng.uniform(0.85, 1.15)
                add_stick(mesh, points, [0.018] * len(points), tuple(part * shade for part in STICK), 5)


def _is_taken(spot: Vec3) -> bool:
    """Is it too close to a ripe vegetable, which stands apart so that everybody notices it?"""
    return any(
        hypot(spot.x - (x + 0.5), spot.z + (y + RIPE_ROW)) < 0.34 for (x, y), _ in VEGETABLES
    )


def _add_bean_stem(mesh: MeshBuilder, rng: random.Random, foot: Vec3, top: Vec3) -> None:
    """One stem with pairs of wide leaves, white flowers in the middle and green pods below them."""
    side = Vec3(0.008, 0, 0.008)
    add_leaf(mesh, [foot - side, foot + side, top + side * 0.5, top - side * 0.5], BEAN_LEAF, 0.15)
    levels = 7
    for level in range(1, levels + 1):
        part = level / levels
        joint = foot + (top - foot) * part
        turn = level * 2.4 + rng.uniform(-0.4, 0.4)
        for angle in (turn, turn + pi):
            out, across = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle))
            long, wide = rng.uniform(0.11, 0.15) * (1.15 - 0.5 * part), rng.uniform(0.028, 0.036)
            middle = joint + out * long * 0.55 + Vec3(0, long * 0.30, 0)
            tip = joint + out * long + Vec3(0, long * 0.15, 0)
            shade = rng.uniform(0.85, 1.2)
            tint = tuple(color_part * shade for color_part in BEAN_LEAF)
            add_leaf(mesh, [joint, middle + across * wide, tip, middle - across * wide], tint, 0.2, out * 0.5)
        out = Vec3(cos(turn + 1.3), 0, sin(turn + 1.3))
        if level in (2, 3):  # a pod points upward, close to the stem
            end = joint + out * 0.05 + Vec3(0, 0.11, 0)
            across = Vec3(-out.z, 0, out.x) * 0.012
            add_leaf(mesh, [joint, joint + out * 0.035 + across, end, joint + out * 0.035 - across], BEAN_POD, 0.15, out)
        elif level in (4, 5):
            for _ in range(2):
                spot = joint + out * rng.uniform(0.025, 0.05) + Vec3(0, rng.uniform(0, 0.03), 0)
                across = Vec3(-out.z, 0, out.x) * 0.014
                add_leaf(mesh, [spot, spot + across + Vec3(0, 0.02, 0), spot + out * 0.02 + Vec3(0, 0.035, 0),
                                spot - across + Vec3(0, 0.02, 0)], BEAN_FLOWER, 0.2, out)

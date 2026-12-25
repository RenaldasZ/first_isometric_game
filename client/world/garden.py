import random
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_jar, add_sheet, add_stick
from client.world.plants import add_leaves, leaf_entity
from client.world.shaders import stone_shader, wood_shader
from client.world.shapes import to_3d
from client.world.terrain import smooth_noise
from shared.world import GARDEN_BEDS, GARDEN_JAR, Area

SOIL = (0.50, 0.36, 0.26)
STICK = (0.58, 0.50, 0.41)


class Garden(Entity):
    """Beds of dark soil with cabbages, onions and beans, and a woven fence behind them."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(12)  # the same garden for every player
        soil, sticks, leaves = MeshBuilder(), MeshBuilder(), MeshBuilder()
        far_bed, near_bed = GARDEN_BEDS
        for bed in GARDEN_BEDS:
            self._add_bed(soil, bed)
        self._plant_beans(leaves, sticks, far_bed)
        self._plant_low(leaves, near_bed)
        self._add_fence(sticks)
        add_jar(soil, to_3d(*GARDEN_JAR), 0.9)  # water for the plants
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

    def _plant_beans(self, leaves: MeshBuilder, sticks: MeshBuilder, bed: Area) -> None:
        """Beans climb up poles."""
        rng = self.random
        x, y, width, _ = bed
        for i in range(width * 2):
            foot = Vec3(x + 0.25 + i * 0.5, 0, -(y + 0.5) + rng.uniform(-0.08, 0.08))
            top = foot + Vec3(rng.uniform(-0.06, 0.06), rng.uniform(1.0, 1.2), 0)
            add_stick(sticks, [foot, top], [0.017, 0.012], STICK, 6)
            spots = []
            for j in range(110):
                t = rng.random() ** 0.8
                angle, away = t * 14 + rng.uniform(-0.9, 0.9), rng.uniform(0.03, 0.15) * (1.2 - t * 0.6)
                spots.append(foot + (top - foot) * t * 0.95 + Vec3(cos(angle) * away, 0.05, sin(angle) * away))
            add_leaves(
                leaves, rng, spots, foot - Vec3(0, 0.4, 0), (0.36, 0.52, 0.22), (0.03, 0.055), (0.02, 0.035),
                sway=0.15,
            )

    def _plant_low(self, leaves: MeshBuilder, bed: Area) -> None:
        """Cabbages in one half of the bed, onions in the other."""
        rng = self.random
        x, y, width, _ = bed
        for i in range(width):
            for row in (0.28, 0.72):
                center = Vec3(x + 0.27 + i * 0.5, 0.13, -(y + row))
                self._add_cabbage(leaves, center, rng.uniform(0.13, 0.17))
        for i in range(width * 3):
            for row in (0.22, 0.5, 0.78):
                root = Vec3(x + width / 2 + 0.12 + i * 0.16, 0.12, -(y + row) + rng.uniform(-0.02, 0.02))
                for _ in range(5):
                    lean = Vec3(rng.gauss(0, 0.05), rng.uniform(0.18, 0.28), rng.gauss(0, 0.05))
                    side = Vec3(0.009, 0, 0.009)
                    self._add_leaf(leaves, [root - side, root + side, root + lean], (0.42, 0.58, 0.30), 0.3)

    def _add_cabbage(self, leaves: MeshBuilder, center: Vec3, size: float) -> None:
        """Rounded leaves in circles: the outer ones lie open, the inner ones close into a head."""
        rng = self.random
        for level, (count, open_by) in enumerate(((8, 1.0), (7, 0.7), (6, 0.42), (4, 0.18))):
            for i in range(count):
                angle = 2 * pi * (i + level * 0.4) / count + rng.uniform(-0.15, 0.15)
                out, side = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle))
                tip = center + out * size * (0.25 + 0.95 * open_by) + Vec3(0, size * (1.15 - 0.75 * open_by), 0)
                middle = center + out * size * (0.35 + 0.45 * open_by) + Vec3(0, size * (0.6 - 0.25 * open_by), 0)
                half = side * size * 0.52
                pale = 1 - open_by
                tint = (0.36 + 0.20 * pale, 0.52 + 0.16 * pale, 0.36 + 0.02 * pale)
                self._add_leaf(leaves, [center, middle + half, tip + half * 0.5, tip - half * 0.5, middle - half],
                               tint, 0.0, out * 0.5 * open_by)

    @staticmethod
    def _add_leaf(
        leaves: MeshBuilder, points: list[Vec3], tint: RgbColor, sway: float, lean=Vec3(0, 0, 0)
    ) -> None:
        """A flat leaf that starts at the first point, which is darker and does not sway."""
        normal = (Vec3(0, 1, 0) + lean).normalized()
        colors = [color.rgba(*(part * 0.6 for part in tint), 0)] + [color.rgba(*tint, sway)] * (len(points) - 1)
        triangles = [index for i in range(1, len(points) - 1) for index in (0, i, i + 1)]
        leaves.add(points, [normal] * len(points), colors, triangles)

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

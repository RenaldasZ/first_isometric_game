"""The ship of Theseus. He came from Athens with black sails, and nobody has changed them."""
from math import pi, sin

from ursina import Entity, Vec3, time

from client.world.boat import Boat
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_sheet, add_stick
from client.world.shaders import plain_shader, wood_shader
from client.world.terrain import WATER_LEVEL, smooth_noise

BIGGER = 2.5  # than a fishing boat
LIES_AT = 13.0, 36.6  # x and y on the map
TURN = 100  # degrees: its front points along the shore
DRAFT = 0.42  # tiles under water
MAST_HEIGHT, SAIL_WIDE, SAIL_TOP, SAIL_LOW = 3.0, 2.1, 2.75, 1.15  # in the sizes of the boat
BLACK: RgbColor = (0.075, 0.070, 0.078)
WOOD: RgbColor = (0.50, 0.40, 0.29)
ROPE: RgbColor = (0.45, 0.36, 0.24)
SEATS = tuple((side * 0.24, along) for along in (-1.05, -0.62, -0.18, 0.62, 1.02) for side in (-1, 1))  # x and z in the boat


class Ship(Entity):
    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent, position=Vec3(LIES_AT[0], WATER_LEVEL - DRAFT, -LIES_AT[1]), rotation_y=TURN, scale=BIGGER)
        hull = Boat((0, 0, 0, 0), turn=0, parent=self)
        hull.position, hull.rotation = Vec3(0, 0, 0), Vec3(0, 0, 0)
        wood, cloth = MeshBuilder(), MeshBuilder()
        add_stick(wood, [Vec3(0, 0.05, 0.2), Vec3(0, MAST_HEIGHT, 0.2)], [0.045, 0.028], WOOD, 10)
        add_stick(wood, [Vec3(-SAIL_WIDE / 2 - 0.15, SAIL_TOP, 0.26), Vec3(0, SAIL_TOP + 0.04, 0.26), Vec3(SAIL_WIDE / 2 + 0.15, SAIL_TOP, 0.26)], [0.018, 0.028, 0.018], WOOD, 8)
        for side in (-1, 1):
            add_stick(wood, [Vec3(0, MAST_HEIGHT - 0.08, 0.2), Vec3(side * 0.60, 0.55, -0.3)], [0.007, 0.007], ROPE, 5)
        for end in (-1.62, 1.62):
            add_stick(wood, [Vec3(0, MAST_HEIGHT - 0.05, 0.2), Vec3(0, 0.72, end)], [0.006, 0.006], ROPE, 5)

        def hangs(u: float, v: float) -> Vec3:
            """u goes across, and v from the yard down."""
            belly = max(sin(pi * u), 0) ** 0.7 * sin(pi * min(v * 0.85 + 0.08, 1)) * 0.40
            wide = SAIL_WIDE * (1 - 0.10 * v)
            low = SAIL_LOW + 0.12 * (1 - sin(pi * u))
            return Vec3((u - 0.5) * wide, SAIL_TOP - (SAIL_TOP - low) * v, 0.27 + belly)

        def tint(u: float, v: float) -> RgbColor:
            seam = 0.70 if min(u * 6 % 1, 1 - u * 6 % 1) < 0.035 else 1.0  # it is sewn from strips
            worn = 0.75 + 0.6 * smooth_noise(u * 9, v * 9, 4)
            return tuple(part * seam * worn for part in BLACK)

        for way in (1, -1):
            add_sheet(cloth, hangs, 36, 28, Vec3(0, 0, way), tint)
        pole = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True)
        pole.set_shader_input("grain_size", 0.5)
        self.sail = Entity(parent=self, model=cloth.build(), shader=plain_shader, double_sided=True)
        self.sail.set_shader_input("shine", 0.02)
        self.age = 0.0

    def rock(self) -> None:
        """Small waves reach it even in a calm bay."""
        self.age += time.dt
        self.y = WATER_LEVEL - DRAFT + 0.035 * sin(self.age * 0.9)
        self.rotation_z = 1.6 * sin(self.age * 0.7)
        self.rotation_x = 0.7 * sin(self.age * 0.55 + 1)
        self.sail.scale_z = 1 + 0.10 * sin(self.age * 1.3) + 0.04 * sin(self.age * 3.7)

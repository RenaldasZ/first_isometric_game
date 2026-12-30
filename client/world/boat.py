from math import cos, pi, sin

from ursina import Entity, Vec3, clamp, scene, time

from client.world.cleanup import set_enabled
from client.world.fleece import Sail
from client.world.meshes import MeshBuilder
from client.world.pieces import RgbColor, add_box, add_sheet, add_stick
from client.world.shaders import wood_shader
from client.world.shapes import ball, lit_shape
from shared.world import BOAT, Area

LENGTH, WIDTH, DEPTH = 3.6, 1.25, 0.55
LIES_AT = -0.02  # height
DRAFT = 0.12  # tiles of the boat that are under water when it floats
FLOAT_SPEED = 1.6  # tiles per second up or down
MAST_AT = Vec3(0, 0.1, 0.35)  # from the middle, a little toward the front
OLD_WOOD = (0.62, 0.54, 0.45)
PAINT = (0.26, 0.46, 0.60)


class Boat(Entity):
    """A small fishing boat pulled up on the sand, its front toward the land.

    It is built standing on its tail, because the grain of the wood runs upward, and then laid down:
    y goes from the tail to the front, x across and -z is up.
    """

    def __init__(self, area: Area = BOAT, turn: float = 172, parent: Entity | None = None) -> None:
        """turn: where its front points, in degrees; 180 = toward the bottom left corner of the screen."""
        x, y, width, height = area
        super().__init__(
            parent=parent or scene, position=(x + width / 2, LIES_AT, -(y + height / 2) + 0.35), rotation=(0, turn, 11)
        )
        self.sail: Sail | None = None
        wood = MeshBuilder()
        for is_inside in (False, True):
            self._add_hull(wood, is_inside)
        for side in (0, 1):  # a thick edge all around
            edge = [self._hull(i / 24, side) for i in range(25)]
            add_stick(wood, edge, [0.035] * 25, OLD_WOOD, 6)
        front, tail = self._hull(1, 0), self._hull(0, 0)
        add_stick(wood, [front + Vec3(0, -0.03, 0.35), front + Vec3(0, 0.05, -0.16)], [0.045, 0.04], OLD_WOOD)
        add_stick(wood, [tail + Vec3(0, 0.03, 0.35), tail + Vec3(0, -0.02, -0.10)], [0.045, 0.04], OLD_WOOD)
        for i in range(4):  # floor boards
            add_box(wood, Vec3((i - 1.5) * 0.16, 0, -0.13), Vec3(0.15, 2.3, 0.03), OLD_WOOD)
        for t in (0.28, 0.52, 0.74):  # seats
            half = abs(self._hull(t, 0).x) * 0.84
            add_box(wood, Vec3(0, (t - 0.5) * LENGTH, -0.36), Vec3(half * 2, 0.24, 0.035), OLD_WOOD)
        for x_shift, tilt in ((-0.16, 0.10), (0.14, -0.07)):  # oars
            low, high = Vec3(x_shift, -1.45, -0.47), Vec3(x_shift + tilt, 1.15, -0.45)
            add_stick(wood, [low, high], [0.022, 0.020], (0.74, 0.66, 0.54), 7)
            add_box(wood, low, Vec3(0.13, 0.55, 0.02), (0.74, 0.66, 0.54))

        hull = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True, rotation_x=90)
        hull.set_shader_input("grain_size", 0.8)
        for side in (0.10, 0.90):  # Greek sailors paint eyes, so the boat can see its way
            spot = self._hull(0.86, side)
            eye = lit_shape(hull, ball(), "#efe8d8", spot, (0.05, 0.17, 0.12))
            lit_shape(eye, ball(), "#18242e", (0.32 if spot.x > 0 else -0.32, 0.05, 0), (0.6, 0.45, 0.55))

    def show_sail(self, is_shown: bool) -> None:
        """It is made when somebody needs it for the first time."""
        if is_shown and not self.sail:
            self.sail = Sail(self)
            self.sail.position = MAST_AT
        if self.sail:
            set_enabled(self.sail, is_shown)

    def refresh(self, water: float) -> None:
        """water: its height here. A flood lifts the boat and rocks it."""
        change = time.dt * FLOAT_SPEED
        self.y += clamp(max(water - DRAFT, LIES_AT) - self.y, -change, change)
        lifted = min((self.y - LIES_AT) * 4, 1)
        now = time.monotonic()
        self.rotation_z = 11 * (1 - lifted) + 5 * lifted * sin(now * 1.3)
        self.rotation_x = 4 * lifted * sin(now * 0.9 + 1)

    @staticmethod
    def _hull(t: float, around: float, shrink: float = 0.0) -> Vec3:
        """t goes from the tail (0) to the front (1), around from one edge over the bottom to the other."""
        along = abs(t * 2 - 1)
        full = max(1 - along ** 2.6, 0.0) ** 0.8
        angle = pi * around
        rise = 0.22 * along ** 2.5  # both ends are higher
        half_width = max(WIDTH / 2 * full - shrink, 0.0)
        deep = (DEPTH + rise) * (1 - 0.18 * along ** 4) - shrink
        return Vec3(cos(angle) * half_width, (t - 0.5) * LENGTH, -(DEPTH + rise - sin(angle) ** 0.75 * deep))

    def _add_hull(self, mesh: MeshBuilder, is_inside: bool) -> None:
        shrink = 0.035 if is_inside else 0.0
        boards = 12

        def tint(u: float, v: float) -> RgbColor:
            board = min(int(v * boards), boards - 1)
            seam = 0.62 if (v * boards) % 1 < 0.14 else 1.0
            is_painted = not is_inside and board in (0, 1, boards - 2, boards - 1)
            shade = seam * (0.9 + 0.14 * (board * 7 % 3) / 2) * (0.75 if is_inside else 1.0)
            return tuple(part * shade for part in (PAINT if is_painted else OLD_WOOD))

        for half in (0, 1):  # left and right, because each one faces another way
            outward = Vec3(1 if half == 0 else -1, 0, 0.6) * (-1 if is_inside else 1)
            add_sheet(
                mesh, lambda u, v: self._hull(min(max(u, 0), 1), min(max((v + half) / 2, 0), 1), shrink),
                24, boards * 2, outward, lambda u, v: tint(u, (v + half) / 2),
            )

"""Blades of grass that stand on the ground and sway in the wind."""
import random
from array import array
from collections.abc import Callable
from math import cos, pi, sin

from panda3d.core import BoundingBox, Point3, Texture, TransparencyAttrib
from ursina import Entity, Vec3, color

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.shaders import blade_shader
from client.world.terrain import grassiness
from shared.world import GRID_HEIGHT, GRID_WIDTH

PATCH = 5  # tiles; the same patch of grass is drawn again and again, turned differently
TUFTS_PER_TILE = 34
BLADES_PER_TUFT = 5
MAP_DETAIL = 4  # pixels per tile in the picture that says where grass grows


class Grass(Entity):
    def __init__(
        self, parent: Entity, how_grassy: Callable[[float, float], float] = grassiness, margin: int = 0,
        detail: int = MAP_DETAIL, map_width: int = GRID_WIDTH, hill: tuple[float, float, float] = (1.0, 0.0, 0.0),
    ) -> None:
        """how_grassy(x, z) goes from 0 to 1. margin: how many tiles outside the map have grass too.

        detail: pixels per tile in the picture that says where grass grows. hill: see blade_shader.
        """
        super().__init__(parent=parent)
        width, height = map_width + 2 * margin, GRID_HEIGHT + 2 * margin
        patch = Entity(shader=blade_shader, double_sided=True, model=self._patch_mesh())
        patch.setTransparency(TransparencyAttrib.MNone)  # alpha means sway here, not opacity
        patch.setShaderInput("grass_map", self._make_grass_map(how_grassy, margin, detail, map_width))
        patch.setShaderInput("map_start", (-margin, -margin))
        patch.setShaderInput("map_size", (width, height))

        patch.setShaderInput("hill", hill)
        if hill[2]:  # the graphics card lifts it, so it is seen higher than it is
            half = PATCH / 2 + 0.2
            blades = patch.find("**/+GeomNode").node()
            blades.setBounds(BoundingBox(Point3(-half, 0, -half), Point3(half, hill[2] + 0.3, half)))

        turns = random.Random(3)
        for x in range(-margin, map_width + margin, PATCH):
            for y in range(-margin, GRID_HEIGHT + margin, PATCH):
                place = self.attachNewNode("grass patch")
                place.setPos(x + PATCH / 2, 0, -(y + PATCH / 2))
                place.setH(turns.randrange(4) * 90)
                patch.instanceTo(place)
        patch.detachNode()  # only the copies are drawn
        self.hide(SUN_VIEW)  # shadows of single blades are too small to see

    @staticmethod
    def _make_grass_map(how_grassy: Callable[[float, float], float], margin: int, detail: int, map_width: int) -> Texture:
        """A small picture for the graphics card: the brighter, the more grass grows there."""
        width, height = (map_width + 2 * margin) * detail, (GRID_HEIGHT + 2 * margin) * detail
        pixels = array("B")
        for row in range(height):
            for column in range(width):
                x, y = (column + 0.5) / detail - margin, (row + 0.5) / detail - margin
                pixels.append(int(how_grassy(x, -y) * 255))
        picture = Texture("grass map")
        picture.setup2dTexture(width, height, Texture.T_unsigned_byte, Texture.F_red)
        picture.setRamImage(pixels.tobytes())
        return picture

    @staticmethod
    def _patch_mesh():
        """Vertex color: red = brightness, green = how grassy a place this blade needs, alpha = sway."""
        rng = random.Random(7)
        mesh = MeshBuilder()
        for _ in range(PATCH * PATCH * TUFTS_PER_TILE):
            x, z = rng.uniform(-PATCH / 2, PATCH / 2), rng.uniform(-PATCH / 2, PATCH / 2)
            needs, shade = rng.uniform(0.45, 0.95), rng.uniform(0.8, 1.0)
            tall = rng.uniform(0.7, 1.25)
            for _ in range(BLADES_PER_TUFT):
                angle, lean = rng.uniform(0, 2 * pi), rng.uniform(0.03, 0.11)
                height, width = rng.uniform(0.07, 0.17) * tall, rng.uniform(0.007, 0.012)
                bx, bz = x + rng.uniform(-0.07, 0.07), z + rng.uniform(-0.07, 0.07)
                side = Vec3(cos(angle) * width, 0, sin(angle) * width)
                base = Vec3(bx, 0, bz)
                tip = Vec3(bx + sin(angle) * lean, height, bz - cos(angle) * lean)
                mesh.add(
                    [base - side, base + side, tip],
                    [Vec3(sin(angle), 1, -cos(angle)).normalized()] * 3,
                    [color.rgba(0.55 * shade, needs, 0, 0)] * 2 + [color.rgba(shade, needs, 0, 1)],
                    [0, 1, 2],
                )
        return mesh.build()

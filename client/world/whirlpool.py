"""The sea turns into a wheel: a hole in the water that grows, turns and swallows a boat."""
from math import cos, pi, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, Vec4, clamp, scene

from client.world.light import SUN_VIEW
from client.world.shaders import whirl_shader
from client.world.terrain import WATER_LEVEL

RADIUS, DEEP, CORE = 6.0, 1.9, 1.35  # tiles: all of it, its middle, and how wide the hole is
CUT = 0.80  # so much of the radius is cut out of the flat sea
AROUND, ACROSS = 96, 40


def _shape() -> Mesh:
    """A flat round plate. The graphics card bends it."""
    vertices, triangles = [], []
    for i in range(ACROSS + 1):
        away = (i / ACROSS) ** 1.6
        vertices += [Vec3(cos(2 * pi * j / AROUND) * away, 0, sin(2 * pi * j / AROUND) * away) for j in range(AROUND + 1)]
    row = AROUND + 1
    for i in range(ACROSS):
        for j in range(AROUND):
            a = i * row + j
            triangles += [a, a + row, a + 1, a + 1, a + row, a + row + 1]
    return Mesh(vertices=vertices, normals=[Vec3(0, 1, 0)] * len(vertices), triangles=triangles)


class Whirlpool(Entity):
    def __init__(self, parent: Entity, place: tuple[float, float]) -> None:
        super().__init__(parent=parent, model=_shape(), shader=whirl_shader, position=Vec3(place[0], WATER_LEVEL + 0.02, -place[1]), double_sided=True)
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.hide(SUN_VIEW)
        self.model.setBin("fixed", 5)
        self.place = place
        self.size = 0.0  # 1 = it has grown
        self.show_size(0.0)

    def show_size(self, size: float) -> None:
        self.size = clamp(size, 0, 1)
        self.enabled = self.size > 0.01
        self.scale = Vec3(max(self.size, 0.01) * RADIUS, 1, max(self.size, 0.01) * RADIUS)
        self.set_shader_input("whirl_size", Vec4(RADIUS * self.size, DEEP * self.size, CORE * self.size, self.size))
        scene.setShaderInput("whirl", Vec3(self.x, self.z, CUT * RADIUS * self.size))

    def height_at(self, away: float) -> float:
        """Of the water, so many tiles from the middle. The same as in the shader."""
        if self.size <= 0.01:
            return WATER_LEVEL
        core, edge = CORE * self.size, CUT * RADIUS * self.size
        flat = 1 / (1 + (edge / core) ** 2)
        return WATER_LEVEL - DEEP * self.size * max(1 / (1 + (away / core) ** 2) - flat, 0) / (1 - flat)

    def close(self) -> None:
        self.show_size(0.0)

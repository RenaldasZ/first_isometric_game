"""The smoke that fills the cave after Polyphemus has struck his fire. The graphics card moves it, see smoke_shader."""
import random

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera, clamp, time

from client.world.cleanup import set_enabled
from client.world.light import SUN_VIEW
from client.world.shaders import smoke_shader

CLOUDS = 56
COMES_IN, GOES_IN = 3.5, 6.0  # seconds


class Smoke(Entity):
    def __init__(self, parent: Entity, place: Vec3) -> None:
        super().__init__(parent=parent, position=place, model=_clouds(), shader=smoke_shader, double_sided=True, enabled=False)
        self.strength = 0.0  # 0 = the air is clean, 1 = as thick as it gets
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 5)  # behind the dust of the blows
        self.hide(SUN_VIEW)
        self.node().setBounds(OmniBoundingVolume())  # the clouds fly out of the shape that Panda knows
        self.node().setFinal(True)

    def show(self, wanted: float, at_once: bool = False) -> None:
        """Every frame. It comes and goes slowly."""
        change = time.dt / (COMES_IN if wanted > self.strength else GOES_IN)
        self.strength = wanted if at_once else self.strength + clamp(wanted - self.strength, -change, change)
        set_enabled(self, self.strength > 0)
        if self.strength > 0:
            self.set_shader_input("strength", self.strength)
            self.set_shader_input("to_right", camera.right)
            self.set_shader_input("to_up", camera.up)


def _clouds() -> Mesh:
    """Squares. The normal holds three numbers that are different for each one."""
    rng = random.Random(23)
    vertices, own, uvs, triangles = [], [], [], []
    for i in range(CLOUDS):
        numbers = Vec3((i + rng.random()) / CLOUDS, rng.random(), rng.random())
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(x, y, 0))
            own.append(numbers)
            uvs.append((x, y))
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    return Mesh(vertices=vertices, normals=own, uvs=uvs, triangles=triangles)

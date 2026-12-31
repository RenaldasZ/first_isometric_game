"""Small lights that fly over the grass on a warm night."""
import random

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera

from client.world.cleanup import set_enabled
from client.world.light import SUN_VIEW
from client.world.shaders import firefly_shader
from client.world.terrain import grassiness
from shared.world import FREE_TILES

COUNT = 130
SIZE = 0.09  # tiles, with the soft light around
HEIGHT = (0.25, 1.3)
GRASSY = 0.6  # they do not fly over sand


class Fireflies(Entity):
    """All of them are one shape. The graphics card moves every one along its own way."""

    def __init__(self) -> None:
        super().__init__(shader=firefly_shader, double_sided=True, enabled=False, model=_make_lights())
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.setShaderInput("to_right", camera.right)
        self.setShaderInput("to_up", camera.up)
        self.node().setBounds(OmniBoundingVolume())  # they fly far from where Panda thinks they are
        self.node().setFinal(True)

    def refresh(self, strength: float) -> None:
        set_enabled(self, strength > 0)
        if self.enabled:
            self.setShaderInput("strength", strength)


def meadow_tiles() -> list[tuple[int, int]]:
    """Where grass grows on the island."""
    return [(x, y) for x, y in FREE_TILES if grassiness(x + 0.5, -y - 0.5) > GRASSY]


def _make_lights() -> Mesh:
    rng, meadow = random.Random(12), meadow_tiles()
    vertices, homes, uvs, colors, triangles = [], [], [], [], []
    for i in range(COUNT):
        x, y = rng.choice(meadow)
        home = Vec3(x + rng.random(), rng.uniform(*HEIGHT), -y - rng.random())
        own = (rng.random(), rng.random(), rng.random(), 1)  # makes its way and its blinking different
        for corner in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(corner[0] * SIZE, corner[1] * SIZE, 0))
            homes.append(home)
            uvs.append(corner)
            colors.append(own)
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    return Mesh(vertices=vertices, normals=homes, uvs=uvs, colors=colors, triangles=triangles)

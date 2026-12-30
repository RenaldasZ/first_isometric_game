"""Bees in the air."""
import random
from functools import cache

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera

from client.world.light import SUN_VIEW
from client.world.shaders import bee_shader

COUNT = 150  # in the biggest swarm
SIZE = 0.06  # tiles, with the wings


@cache
def _bees() -> Mesh:
    """All of them are one shape. The graphics card moves every one along its own way, see bee_shader."""
    rng = random.Random(8)
    vertices, owns, uvs, triangles = [], [], [], []
    for i in range(COUNT):
        own = Vec3(i / COUNT, rng.random(), rng.random())  # makes its way different
        for corner in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(corner[0] * SIZE, corner[1] * SIZE, 0))
            owns.append(own)
            uvs.append(corner)
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    return Mesh(vertices=vertices, normals=owns, uvs=uvs, triangles=triangles)


class BeeCloud(Entity):
    """Many bees around one place. strength: how many of them there are, from 0 to 1. spread: tiles from the middle."""

    def __init__(self, parent: Entity, place: Vec3, strength: float, spread: float) -> None:
        super().__init__(parent=parent, position=place, shader=bee_shader, double_sided=True)
        _bees().instanceTo(self)
        self.strength, self.spread = strength, spread
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.setShaderInput("to_right", camera.right)
        self.setShaderInput("to_up", camera.up)
        self.node().setBounds(OmniBoundingVolume())  # they fly far from where Panda thinks they are
        self.node().setFinal(True)
        self.show_bees(Vec3(0, 0, 0))

    def show_bees(self, trail: Vec3) -> None:
        """trail: how far behind the last ones are when the swarm flies fast."""
        self.setShaderInput("strength", self.strength)
        self.setShaderInput("spread", self.spread)
        self.setShaderInput("trail", trail)

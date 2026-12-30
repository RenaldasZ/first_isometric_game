"""Bubbles that rise from the sea bottom and from the mouths of players, and the small dust that floats in the water."""
import random

from panda3d.core import ClockObject, OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera, time

from client.world.light import SUN_VIEW
from client.world.shaders import bubble_shader

BREATHES_EVERY = 3.6  # seconds
BREATH_BUBBLES = 9
BREATH_RISES = 4.0  # tiles


class Bubbles(Entity):
    """All of them are one shape. The graphics card moves every one along its own way."""

    def __init__(
        self, parent: Entity | None, rng: random.Random, homes: list[Vec3], sizes: tuple[float, float], rise: float, is_dust: bool = False,
    ) -> None:
        """homes: where each one begins. rise: how many tiles it goes up; dust sinks."""
        super().__init__(parent=parent or Entity(), shader=bubble_shader, double_sided=True, model=_make_squares(rng, homes, sizes))
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 7)
        self.hide(SUN_VIEW)
        self.setShaderInput("to_right", camera.right)
        self.setShaderInput("to_up", camera.up)
        self.setShaderInput("rise", rise)
        self.setShaderInput("began", -1.0)
        self.setShaderInput("is_dust", float(is_dust))
        self.node().setBounds(OmniBoundingVolume())  # they are far from where Panda thinks they are
        self.node().setFinal(True)


class Breath:
    """What one player breathes out. The bubbles stay where they were made, and the player goes on."""

    def __init__(self, parent: Entity, seed: int) -> None:
        rng = random.Random(seed)
        homes = [Vec3(rng.gauss(0, 0.05), rng.gauss(0, 0.04), rng.gauss(0, 0.05)) for _ in range(BREATH_BUBBLES)]
        self.bubbles = Bubbles(parent, rng, homes, (0.018, 0.050), BREATH_RISES)
        self.bubbles.setShaderInput("began", 1e9)  # not yet
        self.next_in = rng.uniform(0.4, BREATHES_EVERY)

    def refresh(self, mouth: Vec3) -> None:
        self.next_in -= time.dt
        if self.next_in <= 0:
            self.next_in = BREATHES_EVERY * random.uniform(0.85, 1.25)
            self.bubbles.position = mouth
            self.bubbles.setShaderInput("began", ClockObject.getGlobalClock().getFrameTime())


def _make_squares(rng: random.Random, homes: list[Vec3], sizes: tuple[float, float]) -> Mesh:
    vertices, normals, uvs, colors, triangles = [], [], [], [], []
    for i, home in enumerate(homes):
        own = (rng.random(), rng.random(), rng.random(), 1)
        size = rng.uniform(*sizes)
        for corner in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(corner[0] * size, corner[1] * size, 0))
            normals.append(home)
            uvs.append(corner)
            colors.append(own)
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    return Mesh(vertices=vertices, normals=normals, uvs=uvs, colors=colors, triangles=triangles)

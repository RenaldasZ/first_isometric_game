"""Butterflies over the flowers, and seeds that float in the sunlight."""
import random
from collections.abc import Callable

from panda3d.core import OmniBoundingVolume, TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera

from client.world.cleanup import set_enabled
from client.world.light import SUN_VIEW
from client.world.shaders import butterfly_shader

BUTTERFLY, SEED = 0.075, 0.020  # half of their size, tiles
SEEDS_PER_BUTTERFLY = 5
KINDS = ((0.96, 0.93, 0.84), (0.97, 0.74, 0.16), (0.93, 0.42, 0.10), (0.40, 0.56, 0.93))


class Butterflies(Entity):
    """All of them are one shape. The graphics card moves every one along its own way."""

    def __init__(self, homes: list[tuple[float, float]], count: int, height: Callable[[float, float], float], parent: Entity | None = None) -> None:
        """homes: x and y on the map where they may live. height(x, z) is that of the ground."""
        super().__init__(shader=butterfly_shader, double_sided=True, enabled=False, model=_make(homes, count, height))
        if parent is not None:
            self.parent = parent
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.setShaderInput("to_right", camera.right)
        self.setShaderInput("to_up", camera.up)
        self.node().setBounds(OmniBoundingVolume())  # they fly far from where Panda thinks they are
        self.node().setFinal(True)

    def refresh(self, strength: float) -> None:
        """0 = they sleep."""
        set_enabled(self, strength > 0)
        if self.enabled:
            self.setShaderInput("strength", strength)


def _make(homes: list[tuple[float, float]], count: int, height: Callable[[float, float], float]) -> Mesh:
    rng = random.Random(23)
    vertices, places, uvs, colors, triangles = [], [], [], [], []
    for i in range(count * (1 + SEEDS_PER_BUTTERFLY)):
        is_seed = i >= count
        x, y = rng.choice(homes)
        x, z = x + rng.random(), -y - rng.random()
        place = Vec3(x, height(x, z) + (rng.uniform(0.3, 2.2) if is_seed else rng.uniform(0.30, 0.75)), z)
        size = SEED * rng.uniform(0.6, 1.2) if is_seed else BUTTERFLY * rng.uniform(0.8, 1.2)
        own = (1.0, 1.0, 0.9, 0.0) if is_seed else (*rng.choice(KINDS), 0.1 + 0.9 * rng.random())
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            vertices.append(Vec3(a * size, b * size, rng.random() if a == b == -1 else 0))
            places.append(place)
            uvs.append((a, b))
            colors.append(own)
        first = 4 * i
        triangles += [first + corner for corner in (0, 1, 2, 0, 2, 3)]
        for corner in range(1, 4):
            vertices[first + corner].z = vertices[first].z  # one number for all four: its way differs from that of others
    return Mesh(vertices=vertices, normals=places, uvs=uvs, colors=colors, triangles=triangles)

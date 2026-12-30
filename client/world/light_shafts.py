"""Sunlight that is seen in misty air or in water."""
import random

from panda3d.core import ColorBlendAttrib
from ursina import Entity, Mesh, Vec3, camera

from client.world.light import SUN_VIEW


def add_light_shafts(
    parent: Entity, rng: random.Random, places: list[Vec3], to_light: Vec3, length: float, widths: tuple[float, float], shader,
) -> Entity:
    """Every one is a flat stripe that faces the camera and leans toward the sun. places: where they touch the ground."""
    across = to_light.cross(-camera.forward).normalized()
    vertices, uvs, triangles = [], [], []
    for i, low in enumerate(places):
        high, side = low + to_light * length, across * rng.uniform(*widths)
        vertices += [low - side, low + side, high + side, high - side]
        uvs += [(-1, 0), (1, 0), (1, 1), (-1, 1)]
        triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
    shafts = Entity(parent=parent, model=Mesh(vertices=vertices, uvs=uvs, triangles=triangles), shader=shader, double_sided=True)
    add_to_picture(shafts)
    return shafts


def add_to_picture(light: Entity, order: int = 5) -> None:
    """It only makes what is behind it brighter. order: things with a bigger number are drawn later."""
    light.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
    light.setDepthWrite(False)
    light.setBin("fixed", order)
    light.hide(SUN_VIEW)

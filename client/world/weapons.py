"""Weapons. Each one stands upright, with the place where the hand holds it at height 0."""
from ursina import Entity, Vec3, color

from client.config import GOLD_COLOR
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import plain_shader, wood_shader
from client.world.shapes import lathe, lit_shape


def make_trident(parent: Entity) -> Entity:
    trident = Entity(parent=parent, shader=plain_shader, color=color.white)
    shaft = lathe(
        [(0.016, -0.80), (0.018, 0), (0.016, 0.92), (0.030, 0.94), (0.030, 0.98), (0, 1.0)], 12
    )
    lit_shape(trident, shaft, GOLD_COLOR)
    lit_shape(trident, "cube", GOLD_COLOR, (0, 1.0, 0), (0.25, 0.025, 0.025))
    for x, length in ((-0.12, 0.24), (0, 0.32), (0.12, 0.24)):
        prong = lathe([(0.013, 0), (0.013, length * 0.6), (0.030, length * 0.62), (0, length)], 10)
        lit_shape(trident, prong, GOLD_COLOR, (x, 1.0, 0))
    trident.combine(include_normals=True)  # one object is much faster to draw than five
    trident.set_shader_input("shine", 0.5)
    trident.double_sided = True
    return trident


def make_pitchfork(parent: Entity) -> Entity:
    """A wooden hay fork, as if grown from one branch: a shaft that splits into three long prongs."""
    fork = MeshBuilder()

    wood = (0.72, 0.66, 0.56)
    add_stick(
        fork, [Vec3(0, -0.80, 0), Vec3(0.006, 0, 0), Vec3(0, 0.86, 0)], [0.017, 0.019, 0.017], wood
    )
    for way in (-1, 0, 1):
        add_stick(
            fork,
            [Vec3(0, 0.80, 0), Vec3(way * 0.06, 0.88, 0), Vec3(way * 0.10, 0.99, 0.01),
             Vec3(way * 0.11, 1.12, 0.025), Vec3(way * 0.105, 1.24, 0.05)],
            [0.014, 0.014, 0.012, 0.010, 0.002], wood,
        )
    pitchfork = Entity(parent=parent, model=fork.build(), shader=wood_shader, double_sided=True)
    pitchfork.set_shader_input("grain_size", 0.25)
    return pitchfork


def make_club(parent: Entity) -> Entity:
    """Thin where the hands hold it, with a knob at the end, so it cannot slip out."""
    shape = lathe(
        [(0, -0.185), (0.027, -0.18), (0.033, -0.165), (0.029, -0.150), (0.020, -0.135), (0.019, 0), (0.021, 0.09),
         (0.040, 0.25), (0.083, 0.50), (0.108, 0.66), (0.098, 0.76), (0.052, 0.82), (0, 0.83)], 14, flutes=0.10,
    )
    shape.colors = [color.rgba(0.62, 0.55, 0.48, 1)] * len(shape.vertices)
    shape.generate()
    club = Entity(parent=parent, model=shape, shader=wood_shader)
    club.set_shader_input("grain_size", 0.3)
    club.double_sided = True
    return club

"""The bush into which Icarus falls."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3

from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import wood_shader
from client.world.sprays import add_crown, spray_entity

WIDE, HIGH = 1.15, 0.66  # tiles: from the middle to the side, and up
SPRAYS, STEMS = 110, 18
BARK = (0.30, 0.22, 0.14)


def make_bush(place: Vec3) -> Entity:
    rng, bush = random.Random(9), Entity(position=place)
    leaves, wood = MeshBuilder(), MeshBuilder()
    add_crown(leaves, rng, Vec3(0, 0.12, 0), Vec3(WIDE, HIGH, WIDE), SPRAYS, 0.72, ("shrub",), (1.0, 1.0, 1.0))
    for i in range(STEMS):
        angle, reach = 2 * pi * i / STEMS + rng.uniform(-0.2, 0.2), rng.uniform(0.4, 0.85)
        end = Vec3(cos(angle) * WIDE * reach, HIGH * rng.uniform(0.6, 0.95), sin(angle) * WIDE * reach)
        add_stick(wood, [Vec3(0, -0.05, 0), end * 0.5 + Vec3(0, 0.12, 0), end], [0.022, 0.014, 0.005], BARK, 5)
    spray_entity(bush, leaves)
    Entity(parent=bush, model=wood.build(), shader=wood_shader).set_shader_input("grain_size", 0.7)
    return bush

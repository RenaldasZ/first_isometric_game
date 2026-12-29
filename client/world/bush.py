"""The bush into which Icarus falls."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3

from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.plants import add_leaves, leaf_entity, random_vector
from client.world.shaders import wood_shader

WIDE, HIGH = 1.15, 0.66  # tiles: from the middle to the side, and up
LEAVES, STEMS = 3600, 18
GREEN, BARK = (0.36, 0.50, 0.19), (0.30, 0.22, 0.14)


def make_bush(place: Vec3) -> Entity:
    rng, bush = random.Random(9), Entity(position=place)
    leaves, wood, spots = MeshBuilder(), MeshBuilder(), []
    while len(spots) < LEAVES:
        way = random_vector(rng).normalized()
        bumps = 1 + 0.12 * sin(5 * way.x + 2) + 0.12 * sin(6 * way.z)
        part = rng.uniform(0.55, 1.0) * bumps
        spots.append(Vec3(way.x * WIDE * part, abs(way.y) * HIGH * part + 0.06, way.z * WIDE * part))
    add_leaves(leaves, rng, spots, Vec3(0, 0.1, 0), GREEN, (0.05, 0.085), (0.024, 0.040), rise=0.5, sway=0.25)
    for i in range(STEMS):
        angle, reach = 2 * pi * i / STEMS + rng.uniform(-0.2, 0.2), rng.uniform(0.4, 0.85)
        end = Vec3(cos(angle) * WIDE * reach, HIGH * rng.uniform(0.6, 0.95), sin(angle) * WIDE * reach)
        add_stick(wood, [Vec3(0, -0.05, 0), end * 0.5 + Vec3(0, 0.12, 0), end], [0.022, 0.014, 0.005], BARK, 5)
    leaf_entity(bush, leaves)
    Entity(parent=bush, model=wood.build(), shader=wood_shader).set_shader_input("grain_size", 0.7)
    return bush

"""A big spiral seashell, like the one into which Triton blows."""
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.world.meshes import MeshBuilder
from client.world.shaders import plain_shader
from client.world.shapes import to_3d
from shared.world import SHELL_TILE

ON_THE_STONE = to_3d(*SHELL_TILE, height=0.85)  # where it lies when nobody holds it
LENGTH = 0.36
TURNS = 5
STEPS, SIDES = 90, 12
WIDEST = 0.072
OUTSIDE, STRIPE, LIP = (0.86, 0.70, 0.52), (0.52, 0.30, 0.18), (0.96, 0.72, 0.62)


def make_shell(parent: Entity) -> Entity:
    """The narrow end, into which one blows, points up. The hand holds it at height 0."""
    mesh = MeshBuilder()
    vertices, colors, triangles = [], [], []
    for i in range(STEPS + 1):  # a tube that becomes thicker while it winds around
        t = i / STEPS
        angle, size = 2 * pi * TURNS * t, WIDEST * (0.10 + 0.90 * t ** 1.5)
        aside = size * 0.55 * min(t * 1.6, 1)  # the narrow end is almost straight
        middle = Vec3(cos(angle) * aside, LENGTH * (0.5 - 0.72 * t ** 0.85), sin(angle) * aside)
        out = Vec3(cos(angle), 0, sin(angle))
        for side in range(SIDES):
            around = 2 * pi * side / SIDES
            vertices.append(middle + (out * cos(around) + Vec3(0, sin(around) * 1.15, 0)) * size * 0.72)
            is_stripe = sin(angle * 4 + around) > 0.55
            colors.append(color.rgba(*(LIP if t > 0.97 else STRIPE if is_stripe else OUTSIDE), 1))
    vertices += [middle] * SIDES  # closes the wide end
    colors += [color.rgba(*LIP, 1)] * SIDES
    for i in range(STEPS + 1):
        for side in range(SIDES):
            a, b = i * SIDES + side, i * SIDES + (side + 1) % SIDES
            triangles += [a, a + SIDES, b, b, a + SIDES, b + SIDES]
    mesh.add(vertices, _outward(vertices), colors, triangles)
    shell = Entity(parent=parent, model=mesh.build(), shader=plain_shader, color=color.white, double_sided=True)
    shell.set_shader_input("shine", 0.35)
    return shell


def _outward(vertices: list[Vec3]) -> list[Vec3]:
    """Away from the middle of the tube at every place."""
    normals = []
    for i in range(0, len(vertices) - SIDES, SIDES):
        circle = vertices[i:i + SIDES]
        middle = sum(circle, Vec3(0, 0, 0)) / SIDES
        normals += [(vertex - middle).normalized() for vertex in circle]
    return normals + [Vec3(0, -1, 0)] * SIDES

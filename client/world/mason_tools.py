"""The hammer and the chisel of Daedalus. Each one stands upright, with the place where the hand holds it at height 0."""
from ursina import Entity, Vec3

from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import plain_shader, wood_shader

HEAD_AT = 0.22  # tiles from the hand to the middle of the head; see tools/daedalus_moves.py
WOOD, BRONZE = (0.46, 0.31, 0.19), (0.62, 0.44, 0.22)


def make_hammer(parent) -> Entity:
    """It hits with the side that looks away from the palm."""
    hammer, handle, head = Entity(parent=parent), MeshBuilder(), MeshBuilder()
    add_stick(handle, [Vec3(0, -0.07, 0), Vec3(0, 0, 0), Vec3(0, HEAD_AT + 0.03, 0)], [0.0165, 0.0150, 0.0125], WOOD, 12)
    ends = ((-0.055, 0.024), (-0.050, 0.028), (-0.022, 0.025), (0.022, 0.025), (0.050, 0.028), (0.055, 0.024))
    add_stick(head, [Vec3(0, HEAD_AT, z) for z, _ in ends], [radius for _, radius in ends], BRONZE, 14)
    Entity(parent=hammer, model=handle.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.2)
    Entity(parent=hammer, model=head.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.45)
    return hammer


def make_chisel(parent) -> Entity:
    """Its edge is below the hand."""
    mesh = MeshBuilder()
    line = ((-0.115, 0.002), (-0.095, 0.0065), (-0.05, 0.0095), (0.095, 0.0105), (0.105, 0.0125), (0.110, 0.0110))
    add_stick(mesh, [Vec3(0, y, 0) for y, _ in line], [radius for _, radius in line], BRONZE, 10)
    chisel = Entity(parent=parent, model=mesh.build(), shader=plain_shader, double_sided=True)
    chisel.set_shader_input("shine", 0.45)
    return chisel

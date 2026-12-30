"""Weapons. Each one stands upright, with the place where the hand holds it at height 0."""
from math import cos, pi, sin

from ursina import Entity, Vec3, color

from client.config import GOLD_COLOR
from client.world.meshes import MeshBuilder
from client.world.pieces import add_sheet, add_stick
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


def make_sea_trident(parent: Entity) -> Entity:
    """For Poseidon: it reaches the ground from his hand, and its side prongs are bent like waves."""
    trident, mesh = Entity(parent=parent), MeshBuilder()
    bronze, gold = (0.80, 0.55, 0.24), (0.89, 0.65, 0.23)
    add_stick(mesh, [Vec3(0, -1.20, 0), Vec3(0, -1.10, 0), Vec3(0, 0, 0), Vec3(0, 0.50, 0)], [0.006, 0.016, 0.017, 0.015], bronze)
    for height in (-1.08, -0.16, 0.16, 0.46, 0.50):
        add_stick(mesh, [Vec3(0, height + up, 0) for up in (-0.012, -0.006, 0.006, 0.012)], [0.016, 0.025, 0.025, 0.016], gold)
    for side in (-1, 1):
        prong = [(0.118 * sin(a), 0.585 - 0.092 * cos(a)) for a in (pi / 2 * k / 9 for k in range(10))]
        prong += [(0.118 - 0.012 * sin(2 * pi * k / 12), 0.585 + 0.190 * k / 12) for k in range(1, 13)]
        add_stick(mesh, [Vec3(side * x, y, 0) for x, y in prong], [0.0130 - 0.0002 * k for k in range(len(prong))], gold)
        add_stick(mesh, [Vec3(side * (0.118 + x), 0.770 + y, 0) for x, y in ((0, 0), (0.002, 0.018), (0.008, 0.095))], [0.009, 0.021, 0.0005], gold)
        curl = [Vec3(side * (0.050 + 0.024 * sin(a)), 0.545 - 0.024 * cos(a) * (1 - a / 9), 0) for a in (k * 0.45 for k in range(11))]
        add_stick(mesh, curl, [0.0075 - 0.0005 * k for k in range(11)], gold)
    add_stick(mesh, [Vec3(0, y, 0) for y in (0.50, 0.60, 0.80, 0.815, 0.93)], [0.015, 0.012, 0.011, 0.026, 0.0005], gold)
    metal = Entity(parent=trident, model=mesh.build(), shader=plain_shader, double_sided=True)
    metal.set_shader_input("shine", 0.5)
    return trident


AXE_HEAD, BLADE_LENGTH = 0.50, 0.20  # tiles: from the hand to the middle of the blades, and from the shaft to an edge
BRONZE, SHARP = (0.86, 0.60, 0.27), (1.0, 0.88, 0.62)


def make_axe(parent: Entity) -> Entity:
    """A long axe with two blades, as on the walls of the palace in Crete.

    Its first child turns around the shaft, so that a blade goes first: see _turn_blades in character.py.
    """
    axe = Entity(parent=parent)
    turning = Entity(parent=axe)

    shaft = MeshBuilder()
    wood = (0.50, 0.36, 0.25)
    add_stick(shaft, [Vec3(0, -0.80, 0), Vec3(0, 0, 0), Vec3(0, AXE_HEAD + 0.10, 0)], [0.020, 0.019, 0.017], wood)
    handle = Entity(parent=turning, model=shaft.build(), shader=wood_shader, double_sided=True)
    handle.set_shader_input("grain_size", 0.25)

    metal = MeshBuilder()
    for way in (-1, 1):
        for side in (-1, 1):
            add_sheet(
                metal, lambda u, v, way=way, side=side: _blade_point(u, v * 2 - 1, way, side), 14, 14, Vec3(side, 0, 0),
                lambda u, v: SHARP if u > 0.86 else BRONZE,
            )
    for bottom, top, radius in ((-0.075, 0.075, 0.030), (-0.090, -0.070, 0.036), (0.070, 0.090, 0.036)):
        add_stick(
            metal, [Vec3(0, AXE_HEAD + bottom, 0), Vec3(0, AXE_HEAD + top, 0)], [radius, radius], BRONZE, sides=14
        )
    for height in (-0.80, -0.44, -0.10):  # rings, so the wood does not split
        add_stick(metal, [Vec3(0, height, 0), Vec3(0, height + 0.025, 0)], [0.023, 0.023], BRONZE, sides=12)
    head = Entity(parent=turning, model=metal.build(), shader=plain_shader, color=color.white, double_sided=True)
    head.set_shader_input("shine", 0.55)
    return axe


SWORD_GUARD, SWORD_LENGTH = 0.062, 0.56  # tiles: from the hand to the blade, and of the blade


def make_sword(parent: Entity) -> Entity:
    """A short bronze sword. Its blade is wider near the end, like a leaf or a feather."""
    metal = MeshBuilder()
    for side in (-1, 1):
        add_sheet(
            metal, lambda u, v, side=side: _leaf_point(u, v * 2 - 1, side), 18, 8, Vec3(side, 0, 0),
            lambda u, v: SHARP if abs(v * 2 - 1) > 0.7 else BRONZE,
        )
    add_stick(metal, [Vec3(0, SWORD_GUARD, -0.062), Vec3(0, SWORD_GUARD, 0.062)], [0.013, 0.013], BRONZE, sides=10)
    add_stick(metal, [Vec3(0, -0.085, 0), Vec3(0, -0.058, 0)], [0.022, 0.024], BRONZE, sides=12)
    leather = (0.24, 0.14, 0.08)
    add_stick(metal, [Vec3(0, -0.06, 0), Vec3(0, 0, 0), Vec3(0, SWORD_GUARD, 0)], [0.015, 0.018, 0.015], leather, sides=10)
    sword = Entity(parent=parent, model=metal.build(), shader=plain_shader, color=color.white, double_sided=True)
    sword.set_shader_input("shine", 0.55)
    return sword


def _leaf_point(along: float, across: float, side: int) -> Vec3:
    """along: 0 = at the guard, 1 = the point. across: from one edge, -1, to the other one, 1."""
    along = min(max(along, 0.0), 1.0)
    half_width = 0.027 + 0.012 * sin(pi * min(along / 0.62, 1) - pi / 2) if along < 0.62 else 0.039 * (
        1 - ((along - 0.62) / 0.38) ** 2.2
    )
    thickness = 0.009 * (1 - across * across) * (1 - along ** 4) + 0.0005
    return Vec3(side * thickness, SWORD_GUARD + SWORD_LENGTH * along, across * half_width)


def _blade_point(along: float, up: float, way: int, side: int) -> Vec3:
    """along: 0 = at the shaft, 1 = the edge. up: -1 = the lower corner, 1 = the upper one."""
    along = min(max(along, 0.0), 1.0)
    half_height = 0.050 + 0.115 * along ** 2.2
    length = BLADE_LENGTH * along * (1 - 0.22 * up * up * along)  # the edge is round
    thickness = 0.020 * (1 - along) ** 0.7 + 0.001
    return Vec3(side * thickness * (1 - 0.3 * up * up), AXE_HEAD + up * half_height, way * (0.015 + length))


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


def make_long_club(parent: Entity) -> Entity:
    """For Heracles: it reaches the ground from his hand, so he can lean on it."""
    club = make_club(parent)
    club.scale_y = 1.08
    return club


def make_tree_club(parent: Entity) -> Entity:
    """For Polyphemus: a whole young olive tree with the stumps of its branches."""
    club = make_club(parent)
    club.scale = (1.35, 1.25, 1.35)
    for height, turn, long in ((0.36, 20, 0.10), (0.47, 200, 0.12), (0.55, 95, 0.09), (0.63, 310, 0.11), (0.72, 150, 0.08)):
        stump = Entity(
            parent=club, model=lathe([(0, 0), (0.034, 0), (0.026, long * 0.5), (0.022, long), (0, long + 0.006)], 9),
            y=height, rotation=(0, turn, 0), shader=wood_shader,
        )
        stump.model.colors = [color.rgba(0.56, 0.49, 0.42, 1)] * len(stump.model.vertices)
        stump.model.generate()
        stump.rotation_x = 58  # out of the trunk and toward its thick end
        stump.position += stump.up * 0.02
        stump.set_shader_input("grain_size", 0.2)
        stump.double_sided = True
    return club

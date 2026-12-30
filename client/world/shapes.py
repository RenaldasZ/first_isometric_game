from collections.abc import Callable, Iterator
from contextlib import contextmanager
from math import atan, cos, degrees, pi, radians, sin, sqrt

from ursina import Entity, Mesh, Vec3, color

from client.world.shaders import plain_shader


Relief = Callable[[float, float], float]  # the height of the ground at x and y on the map
_relief: Relief | None = None  # of the place that is shown now; None = it is flat, as almost everywhere


def stand_on(relief: Relief | None) -> None:
    """From now on everybody walks on this ground."""
    global _relief
    _relief = relief


@contextmanager
def flat_ground() -> Iterator[None]:
    """While another place is being made."""
    here = _relief
    stand_on(None)
    try:
        yield
    finally:
        stand_on(here)


def ground_at(x: float, y: float) -> float:
    return _relief(x, y) if _relief else 0.0


def slope_at(x: float, y: float) -> float:
    """How many degrees the ground goes up toward smaller y."""
    return degrees(atan((_relief(x, y - 0.3) - _relief(x, y + 0.3)) / 0.6)) if _relief else 0.0


def to_3d(x: float, y: float, height: float = 0) -> Vec3:
    """Convert a map position to the 3D point at the center of that tile. height: above the ground."""
    return Vec3(x + 0.5, ground_at(x + 0.5, y + 0.5) + height, -(y + 0.5))


def is_hidden_behind(
    thing: tuple[float, float], position: tuple[float, float],
    half_width: float, nearest: float, farthest: float,
) -> bool:
    """Does the thing cover this map position, as seen by the camera?

    nearest and farthest say how far behind the thing its cover starts and ends.
    """
    dx, dy = position[0] - thing[0], position[1] - thing[1]
    sideways = abs(dx - dy) / sqrt(2)
    away = -(dx + dy) / sqrt(2)
    return sideways < half_width and nearest < away < farthest


def lit_shape(parent: Entity, model, hex_color: str, position=(0, 0, 0), scale=1, shine=0.0) -> Entity:
    """Create a one-color shape that is lit by the sun and casts a shadow."""
    shape = Entity(
        parent=parent, model=model, color=color.hex(hex_color), position=position, scale=scale,
        shader=plain_shader,
    )
    shape.set_shader_input("shine", shine)
    return shape


def lathe(profile: list[tuple[float, float]], sides: int = 16, flutes: float = 0.0) -> Mesh:
    """Spin a profile of (radius, height) points around the vertical axis, like a potter's wheel.

    flutes > 0 cuts grooves into the side, as on a Greek column.
    """
    vertices, normals, triangles = [], [], []
    for i, (radius, height) in enumerate(profile):
        before, after = profile[max(i - 1, 0)], profile[min(i + 1, len(profile) - 1)]
        slope_y, slope_r = after[1] - before[1], after[0] - before[0]
        for side in range(sides + 1):
            angle = 2 * pi * side / sides
            r = radius * (1 - flutes * (side % 2))
            vertices.append(Vec3(cos(angle) * r, height, sin(angle) * r))
            normals.append(Vec3(cos(angle) * slope_y, -slope_r, sin(angle) * slope_y).normalized())
    row = sides + 1
    for i in range(len(profile) - 1):
        for side in range(sides):
            a, b = i * row + side, i * row + side + 1
            triangles += [a, a + row, b, b, a + row, b + row]
    return Mesh(vertices=vertices, triangles=triangles, normals=normals)


def ball(sides: int = 16) -> Mesh:
    """1 wide. Ursina's own "sphere" takes most of a second to load."""
    steps = sides // 2
    return lathe([(0.5 * sin(pi * i / steps), -0.5 * cos(pi * i / steps)) for i in range(steps + 1)], sides)


def eyelid(sides: int = 20) -> Mesh:
    """A little more than half of a hollow ball, 1 wide, with the open side down."""
    steps = 9
    angles = [radians(96) * i / steps for i in range(steps + 1)]
    return lathe([(0.5 * sin(a), 0.5 * cos(a)) for a in reversed(angles)], sides)


def flat_square(width: float, height: float) -> Mesh:
    """Stands upright on its lower edge. Goes from -1 to 1 sideways and from 0 to 1 upward for the fire shader."""
    x = width / 2
    return Mesh(
        vertices=[Vec3(-x, 0, 0), Vec3(x, 0, 0), Vec3(x, height, 0), Vec3(-x, height, 0)],
        triangles=[0, 1, 2, 0, 2, 3], uvs=[(-1, 0), (1, 0), (1, 1), (-1, 1)],
    )


def ring(inner: float, outer: float, sides: int = 48, half_angle: float = 180) -> Mesh:
    """A flat ring lying on the ground, or only a part of it: so many degrees to each side of the forward direction."""
    vertices, triangles = [], []
    for side in range(sides + 1):
        angle = pi / 2 + radians(half_angle) * (2 * side / sides - 1)
        for radius in (inner, outer):
            vertices.append(Vec3(cos(angle) * radius, 0, sin(angle) * radius))
    for i in range(0, sides * 2, 2):
        triangles += [i, i + 1, i + 2, i + 1, i + 3, i + 2]
    return Mesh(vertices=vertices, triangles=triangles)


def foam(radius: float, sides: int = 48) -> Mesh:
    """White water around something that stands in it: a wavy ring that fades out at both edges."""
    vertices, colors, triangles = [], [], []
    for side in range(sides + 1):
        angle = 2 * pi * side / sides
        wave = 1 + 0.10 * sin(angle * 5) + 0.07 * sin(angle * 11 + 1)
        for part, strength in ((0.55, 0), (0.8, 0.75), (1.0, 0.35), (1.35, 0)):
            away = radius * part * wave
            vertices.append(Vec3(cos(angle) * away, 0, sin(angle) * away))
            colors.append(color.rgba(1, 1, 1, strength))
    for i in range(0, sides * 4, 4):
        for j in range(i, i + 3):
            triangles += [j, j + 1, j + 4, j + 1, j + 5, j + 4]
    return Mesh(vertices=vertices, triangles=triangles, colors=colors)

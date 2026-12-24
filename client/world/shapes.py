from ursina import Entity, Vec3, color
from ursina.shaders import lit_with_shadows_shader


def to_3d(x: float, y: float, height: float = 0) -> Vec3:
    """Convert a map position to the 3D point at the center of that tile."""
    return Vec3(x + 0.5, height, -(y + 0.5))


def lit_shape(parent: Entity, model: str, hex_color: str, position, scale) -> Entity:
    """Create a simple shape that is lit by the sun and casts a shadow."""
    return Entity(
        parent=parent, model=model, color=color.hex(hex_color), position=position, scale=scale,
        shader=lit_with_shadows_shader,
    )

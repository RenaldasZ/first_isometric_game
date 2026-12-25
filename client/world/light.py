from panda3d.core import BitMask32
from ursina import DirectionalLight, Entity, Vec3, destroy

from shared.world import GRID_HEIGHT, GRID_WIDTH

SUN_DIRECTION = Vec3(1, -2, 0.6)  # shaders.py uses the opposite direction
SHADOW_MARGIN = 5  # tiles around the map that also get shadows
SUN_VIEW = BitMask32.bit(5)  # hide(SUN_VIEW) leaves something out of the shadows


def add_sun() -> DirectionalLight:
    sun = DirectionalLight(shadow_map_resolution=(4096, 4096))
    sun.look_at(SUN_DIRECTION)
    sun._light.setCameraMask(SUN_VIEW)

    # Shadows are only drawn inside this box, so their detail is not wasted on the open sea.
    box = Entity(
        model="cube",
        position=(GRID_WIDTH / 2, 0, -GRID_HEIGHT / 2),
        scale=(GRID_WIDTH + 2 * SHADOW_MARGIN, 5, GRID_HEIGHT + 2 * SHADOW_MARGIN),
    )
    sun.update_bounds(box)
    destroy(box)
    return sun

"""The light of the day and of the night. In the evening the sun goes down, and then the moon lights the island.

The night is a part of one player's story, so only their own screen gets dark.
"""
import builtins
from math import cos, radians, sin

from panda3d.core import BitMask32, PandaNode
from ursina import DirectionalLight, Entity, Vec3, clamp, scene, time

from shared.world import GRID_HEIGHT, GRID_WIDTH, PlaceName

SHADOW_MARGIN = 5  # tiles around the map that also get shadows
SUN_VIEW = BitMask32.bit(5)  # hide(SUN_VIEW) leaves something out of the shadows
PLAYER_VIEW = PandaNode.getAllCameraMask() & ~SUN_VIEW  # hide(PLAYER_VIEW) leaves only the shadow

EVENING_TIME = 45.0  # seconds
SUN_SETS_AT = 0.55  # part of the evening
SUN_HEIGHT, SUNSET_HEIGHT, MOON_HEIGHT = 60.0, 16.0, 44.0  # degrees above the horizon
SUN_SIDE, MOON_SIDE = Vec3(-0.857, 0, -0.514), Vec3(-0.974, 0, 0.225)  # where they are, seen from above
LAMPS_LIT = (0.35, 0.65)  # when the fire and the window begin to shine, and when they do it fully

Tint = tuple[float, float, float]
# In the forest it is always a misty morning: the sun is lower, and the light that comes from the sky is green.
FOREST_SUN_HEIGHT = 47.0  # degrees
FOREST_SUN = Vec3(-0.857, 0, -0.514) * cos(radians(FOREST_SUN_HEIGHT)) + Vec3(0, sin(radians(FOREST_SUN_HEIGHT)), 0)
FOREST_LIGHT: Tint = (1.12, 1.02, 0.80)
FOREST_SKY: Tint = (0.86, 1.02, 0.82)
MIST_COLOR = Vec3(0.30, 0.42, 0.38)
# (part of the evening, color of the sun or the moon, color of the sky). At noon both are 1, see SUN and SKY in shaders.py.
EVENING: tuple[tuple[float, Tint, Tint], ...] = (
    (0.00, (1.00, 1.00, 1.00), (1.00, 1.00, 1.00)),
    (0.25, (0.98, 0.72, 0.46), (0.88, 0.76, 0.76)),
    (0.42, (0.66, 0.30, 0.13), (0.66, 0.52, 0.60)),
    (0.55, (0.00, 0.00, 0.00), (0.44, 0.42, 0.56)),
    (0.65, (0.00, 0.00, 0.00), (0.32, 0.35, 0.49)),
    (1.00, (0.22, 0.33, 0.58), (0.25, 0.30, 0.42)),
)


class Daylight:
    def __init__(self) -> None:
        self.night = 0.0  # 0 = day, 1 = night
        self.is_in_forest = False
        self.lamps = 0.0  # how strongly the fire and the window shine
        # Shadows are only drawn inside this box, so their detail is not wasted on the open sea.
        self._box = Entity(
            model="cube",
            position=(GRID_WIDTH / 2, 0, -GRID_HEIGHT / 2),
            scale=(GRID_WIDTH + 2 * SHADOW_MARGIN, 5, GRID_HEIGHT + 2 * SHADOW_MARGIN),
        )
        self._box.hide()
        self._sun = DirectionalLight(shadow_map_resolution=(4096, 4096))
        self._sun._light.setCameraMask(SUN_VIEW)
        builtins.base.cam.node().setCameraMask(PLAYER_VIEW)
        self._sun.update_bounds(self._box)
        self._light_up()

    def refresh(self, is_night: bool) -> None:
        """The night comes slowly. After it, the day is here at once."""
        if is_night and self.night < 1:
            self.night = min(self.night + time.dt / EVENING_TIME, 1.0)
            self._light_up()
        elif not is_night and self.night > 0:
            self.set(False)

    def set(self, is_night: bool) -> None:
        """At once, for example when the player comes back to the game."""
        self.night = float(is_night)
        self._light_up()

    def go_to(self, place: PlaceName) -> None:
        """Every place has its own light."""
        self.is_in_forest = place == "forest"
        self._light_up()

    def _light_up(self) -> None:
        """All shaders of the world read these numbers."""
        to_light = FOREST_SUN if self.is_in_forest else way_to_light(self.night)
        light, sky = (FOREST_LIGHT, FOREST_SKY) if self.is_in_forest else tints(self.night)
        first, last = LAMPS_LIT
        self.lamps = clamp((self.night - first) / (last - first), 0, 1)
        self._sun.look_at(-to_light)
        scene.setShaderInput("to_light", to_light)
        scene.setShaderInput("light_tint", Vec3(*light))
        scene.setShaderInput("sky_tint", Vec3(*sky))
        scene.setShaderInput("lamps", self.lamps)
        scene.setShaderInput("mist", float(self.is_in_forest))
        scene.setShaderInput("mist_color", MIST_COLOR)


def way_to_light(night: float) -> Vec3:
    """From the ground to the sun, or later to the moon."""
    if night < SUN_SETS_AT:
        height, side = SUN_HEIGHT + (SUNSET_HEIGHT - SUN_HEIGHT) * night / SUN_SETS_AT, SUN_SIDE
    else:
        height, side = MOON_HEIGHT, MOON_SIDE
    angle = radians(height)
    return side * cos(angle) + Vec3(0, sin(angle), 0)


def tints(night: float) -> tuple[Tint, Tint]:
    """The color of the sun or the moon, and of the sky."""
    for (start, *before), (end, *after) in zip(EVENING, EVENING[1:]):
        if night <= end:
            part = (night - start) / (end - start)
            return tuple(
                tuple(a + (b - a) * part for a, b in zip(old, new)) for old, new in zip(before, after)
            )
    return EVENING[-1][1:]

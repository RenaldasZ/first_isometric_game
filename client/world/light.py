"""The light of every place, of the day and of the night. In the evening the sun goes down, and then the moon lights the island.

The night is a part of one player's story, so only their own screen gets dark.
"""
import builtins
from dataclasses import dataclass
from math import cos, radians, sin

from panda3d.core import BitMask32, PandaNode
from ursina import DirectionalLight, Entity, Vec3, Vec4, clamp, scene, time

from client.world.wall_map import stop_light
from shared.bull_yard import FIRES as YARD_FIRES
from shared.bull_yard import YARD
from shared.cave import EMBERS, HALF_LENGTH, OPENING_Y
from shared.cave import CENTER as CAVE_CENTER
from shared.crete import FIRES, HILL
from shared.labyrinth import WAY_OUT
from shared.places import PLACES
from shared.seabed import PEARLS
from shared.throne_hall import BRAZIERS, HALL
from shared.world import FIRE_TILE, GRID_HEIGHT, HOUSE, PlaceName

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
# In the cave the sun comes only through the opening. The rest is lit by the fire, and there it is dark.
CAVE_SUN_HEIGHT = 23.0  # degrees
CAVE_SUN = Vec3(-0.98, 0, -0.20) * cos(radians(CAVE_SUN_HEIGHT)) + Vec3(0, sin(radians(CAVE_SUN_HEIGHT)), 0)
CAVE_LIGHT: Tint = (0.80, 0.82, 0.72)
CAVE_SKY: Tint = (0.20, 0.21, 0.24)
CAVE_NIGHT_SKY: Tint = (0.15, 0.16, 0.22)
CAVE_MOON = Vec4(1.7, 2.5, 4.2, 14)  # through the opening, until the stone closes it
# On Crete it is always evening: the sun goes down over the sea, and the front of the palace is red.
CRETE_SUN_HEIGHT = 24.0  # degrees
CRETE_SUN = Vec3(-0.66, 0, -0.75) * cos(radians(CRETE_SUN_HEIGHT)) + Vec3(0, sin(radians(CRETE_SUN_HEIGHT)), 0)
CRETE_LIGHT: Tint = (1.20, 0.78, 0.45)
CRETE_SKY: Tint = (0.80, 0.66, 0.72)
CRETE_HAZE = Vec3(0.40, 0.27, 0.25)
# In the hall of Minos it shines through the windows in the left wall.
HALL_SUN_HEIGHT = 21.0  # degrees
HALL_SUN = Vec3(-0.985, 0, -0.17) * cos(radians(HALL_SUN_HEIGHT)) + Vec3(0, sin(radians(HALL_SUN_HEIGHT)), 0)
HALL_LIGHT: Tint = (1.70, 1.02, 0.52)
HALL_SKY: Tint = (0.40, 0.34, 0.36)
# In the yard behind it the same sun comes over the low walls, so that the pictures on the far wall are bright.
YARD_SUN_HEIGHT = 30.0  # degrees
YARD_SUN = Vec3(-0.42, 0, -0.907) * cos(radians(YARD_SUN_HEIGHT)) + Vec3(0, sin(radians(YARD_SUN_HEIGHT)), 0)
YARD_LIGHT: Tint = (1.24, 0.84, 0.52)
# On the sea bottom it falls almost straight from above, and everything is blue and green.
SEA_SUN_HEIGHT = 66.0  # degrees
SEA_SUN = Vec3(-0.80, 0, -0.60) * cos(radians(SEA_SUN_HEIGHT)) + Vec3(0, sin(radians(SEA_SUN_HEIGHT)), 0)
SEA_LIGHT: Tint = (0.29, 0.60, 0.80)
SEA_SKY: Tint = (0.32, 0.57, 0.75)
SEA_HAZE = Vec3(0.010, 0.115, 0.185)
# In the labyrinth there is no sun at all, and the sky is only as bright as the eye needs to see where a wall is.
LABYRINTH_SKY: Tint = (0.045, 0.050, 0.066)
OTHER_TORCH = Vec4(5.4, 2.8, 1.15, 7)
HALL_REACH = 15.0  # tiles
EMBERS_AT_NIGHT = 0.9  # so much brighter they seem
# (part of the evening, color of the sun or the moon, color of the sky). At noon both are 1, see SUN and SKY in shaders.py.
EVENING: tuple[tuple[float, Tint, Tint], ...] = (
    (0.00, (1.00, 1.00, 1.00), (1.00, 1.00, 1.00)),
    (0.25, (0.98, 0.72, 0.46), (0.88, 0.76, 0.76)),
    (0.42, (0.66, 0.30, 0.13), (0.66, 0.52, 0.60)),
    (0.55, (0.00, 0.00, 0.00), (0.44, 0.42, 0.56)),
    (0.65, (0.00, 0.00, 0.00), (0.32, 0.35, 0.49)),
    (1.00, (0.22, 0.33, 0.58), (0.25, 0.30, 0.42)),
)


@dataclass(frozen=True)
class Lamps:
    """Two small lights: a fire and a window. Each has a place, a color and how far it reaches."""

    fire: Vec3
    fire_light: Vec4
    window: Vec3
    window_light: Vec4


ISLAND_LAMPS = Lamps(
    Vec3(FIRE_TILE[0] + 0.5, 0.75, -FIRE_TILE[1] - 0.5), Vec4(5.2, 2.1, 0.62, 9),
    Vec3(HOUSE[0] + HOUSE[2] / 2 + 0.9, 1.15, -HOUSE[1] - HOUSE[3] - 0.4), Vec4(2.4, 1.15, 0.42, 5),
)
CAVE_LAMPS = Lamps(  # the window is the opening
    Vec3(EMBERS[0] + EMBERS[2] / 2, 0.9, -EMBERS[1] - EMBERS[3] / 2), Vec4(6.4, 2.3, 0.62, 15),
    Vec3(CAVE_CENTER[0] - HALF_LENGTH - 2.2, 2.2, -OPENING_Y), Vec4(3.4, 3.9, 3.6, 14),
)


def _bowls(tiles: tuple[tuple[int, int], ...], height: float, reach: float) -> Lamps:
    """Two bronze bowls with fire. height: of the light."""
    first, second = (Vec3(x + 0.5, height, -(y + 0.5)) for x, y in tiles)
    return Lamps(first, Vec4(4.6, 1.8, 0.55, reach), second, Vec4(4.2, 1.65, 0.50, reach))


def _pearls() -> Lamps:
    first, second = (Vec3(x + 1.0, 1.9, -(y + 1.0)) for x, y in PEARLS)
    return Lamps(first, Vec4(1.25, 1.05, 0.70, 8), second, Vec4(1.25, 1.05, 0.70, 8))


# The window is the door. The fire is the torch of another player, see light_other_torch.
LABYRINTH_LAMPS = Lamps(Vec3(0, 0, 0), Vec4(0, 0, 0, 1), Vec3(WAY_OUT[0] - 0.8, 1.35, -WAY_OUT[1] - 1), Vec4(3.6, 2.0, 1.0, 8))

LAMPS: dict[PlaceName, Lamps] = {
    "island": ISLAND_LAMPS, "forest": ISLAND_LAMPS, "cave": CAVE_LAMPS, "crete": _bowls(FIRES, HILL + 1.75, 7), "throne": _bowls(BRAZIERS, 1.5, 10),
    "yard": _bowls(YARD_FIRES, 1.55, 8), "seabed": _pearls(), "labyrinth": LABYRINTH_LAMPS,
}


class Daylight:
    def __init__(self) -> None:
        self.lifted_mist = 0.0
        self.night = 0.0  # 0 = day, 1 = night
        self.cave_dusk = 0.0  # the same in the cave: there the evening comes with its master
        self.cave_closed = 0.0  # 1 = no light comes through the opening
        self.place: PlaceName = "island"
        scene.setShaderInput("seen_middle", Vec3(0, 0, 0))
        self.lamps = 0.0  # how strongly the fire and the window shine
        # Shadows are only drawn inside this box, so their detail is not wasted on the open sea.
        self._box = Entity(model="cube", scale_y=5)
        self._box.hide()
        self._sun = DirectionalLight(shadow_map_resolution=(4096, 4096))
        self._sun._light.setCameraMask(SUN_VIEW)
        builtins.base.cam.node().setCameraMask(PLAYER_VIEW)
        self.go_to("island")

    def refresh(self, is_night: bool, cave_dusk: float = 0.0, cave_closed: float = 0.0) -> None:
        """The night comes slowly. After it, the day is here at once."""
        if (cave_dusk, cave_closed) != (self.cave_dusk, self.cave_closed):
            self.cave_dusk, self.cave_closed = cave_dusk, cave_closed
            self._light_up()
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
        self.place = place
        if place == "cave":
            size = 2 * HALF_LENGTH + 2 * SHADOW_MARGIN
            self._box.position, self._box.scale = Vec3(CAVE_CENTER[0], 3, -CAVE_CENTER[1]), Vec3(size, 10, size)
        elif place in ("throne", "yard"):
            x, y, width, depth = HALL if place == "throne" else YARD
            size = max(width, depth) + 2 * SHADOW_MARGIN
            self._box.position, self._box.scale = Vec3(x + width / 2, 3, -(y + depth / 2)), Vec3(size, 10, size)
        elif place in ("crete", "seabed"):
            self._box.position = Vec3(PLACES[place].width / 2, 5, -GRID_HEIGHT / 2)
            self._box.scale = Vec3(PLACES[place].width + 2 * SHADOW_MARGIN, 14, GRID_HEIGHT + 2 * SHADOW_MARGIN)
        else:
            width = PLACES[place].width
            self._box.position = Vec3(width / 2, 0, -GRID_HEIGHT / 2)
            self._box.scale = Vec3(width + 2 * SHADOW_MARGIN, 5, GRID_HEIGHT + 2 * SHADOW_MARGIN)
        lamps = LAMPS[place]
        scene.setShaderInput("fire_place", lamps.fire)
        scene.setShaderInput("window_place", lamps.window)
        scene.setShaderInput("land", (PLACES[place].width, GRID_HEIGHT))
        stop_light(place == "labyrinth")
        self._light_up()
        self._sun.update_bounds(self._box)

    def light_other_torch(self, place: Vec3 | None, burning: float = 1.0) -> None:
        """In the labyrinth: of the nearest other player. None = nobody is near."""
        scene.setShaderInput("fire_place", place or Vec3(0, 0, 0))
        scene.setShaderInput("fire_light", _brighter(OTHER_TORCH, burning) if place else LABYRINTH_LAMPS.fire_light)

    def lift_mist(self, amount: float) -> None:
        """Out at sea there is less of it. 1 = the air is clear."""
        if amount != self.lifted_mist:
            self.lifted_mist = amount
            self._show_mist()

    def _show_mist(self) -> None:
        scene.setShaderInput("mist", (1 - self.lifted_mist) * (self.place in ("forest", "crete", "yard", "seabed")))

    def light_hall(self, place: Vec3 | None, light: Vec3) -> None:
        """In the labyrinth: torches on the walls of the dark hall, or stars above it. From there nobody sees the door. None = only the door."""
        if self.place == "labyrinth":
            scene.setShaderInput("window_place", place or LABYRINTH_LAMPS.window)
            scene.setShaderInput("window_light", Vec4(*light, HALL_REACH) if place else LABYRINTH_LAMPS.window_light)

    def _light_up(self) -> None:
        """All shaders of the world read these numbers."""
        match self.place:
            case "forest":
                to_light, light, sky = FOREST_SUN, FOREST_LIGHT, FOREST_SKY
            case "crete":
                to_light, light, sky = CRETE_SUN, CRETE_LIGHT, CRETE_SKY
            case "throne":
                to_light, light, sky = HALL_SUN, HALL_LIGHT, HALL_SKY
            case "yard":
                to_light, light, sky = YARD_SUN, YARD_LIGHT, CRETE_SKY
            case "labyrinth":
                to_light, light, sky = YARD_SUN, (0.0, 0.0, 0.0), LABYRINTH_SKY
            case "seabed":
                to_light, light, sky = SEA_SUN, SEA_LIGHT, SEA_SKY
            case "cave":
                red = 1 - 0.5 * self.cave_dusk  # of the evening
                to_light = CAVE_SUN
                light = tuple(part * (1 - self.cave_dusk) * color for part, color in zip(CAVE_LIGHT, (1, red, red * red)))
                sky = tuple(day + (night - day) * self.cave_dusk for day, night in zip(CAVE_SKY, CAVE_NIGHT_SKY))
            case _:
                to_light, (light, sky) = way_to_light(self.night), tints(self.night)
        lamps, dusk = LAMPS[self.place], self.cave_dusk if self.place == "cave" else 0.0
        scene.setShaderInput("fire_light", _brighter(lamps.fire_light, 1 + EMBERS_AT_NIGHT * dusk))
        scene.setShaderInput("window_light", _brighter(
            lamps.window_light * (1 - dusk) + CAVE_MOON * dusk if dusk else lamps.window_light, 1 - self.cave_closed if self.place == "cave" else 1,
        ))
        first, last = LAMPS_LIT
        self._show_mist()
        self.lamps = 1.0 if self.place in ("cave", "crete", "throne", "yard", "labyrinth", "seabed") else clamp((self.night - first) / (last - first), 0, 1)
        self._sun.look_at(-to_light)
        scene.setShaderInput("to_light", to_light)
        scene.setShaderInput("light_tint", Vec3(*light))
        scene.setShaderInput("sky_tint", Vec3(*sky))
        scene.setShaderInput("lamps", self.lamps)
        scene.setShaderInput("mist_color", {"crete": CRETE_HAZE, "yard": CRETE_HAZE, "seabed": SEA_HAZE}.get(self.place, MIST_COLOR))
        scene.setShaderInput("under_water", float(self.place == "seabed"))


def _brighter(lamp: Vec4, times: float) -> Vec4:
    """The last number says how far it reaches."""
    return Vec4(lamp[0] * times, lamp[1] * times, lamp[2] * times, lamp[3])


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

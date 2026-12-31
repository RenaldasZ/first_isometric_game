"""The sea around the island. In a flood it draws back, and then a wave runs over the land.

The shape of the water is calculated twice by the same rules: here, for the boat and the spray,
and in shaders.py (sea_height), for the picture. Whoever changes one has to change the other.
"""
from collections.abc import Callable
from dataclasses import dataclass
from math import exp, sin, sqrt

from panda3d.core import ColorBlendAttrib
from ursina import Entity, Vec3, Vec4

from client.world.cleanup import set_enabled
from client.world.light import SUN_VIEW
from client.world.meshes import surface_mesh
from client.world.shaders import WAVE_DEEPER, WAVE_OVER_LAND, WAVE_STEEP, water_shader
from client.world.terrain import BEACH, WATER_LEVEL, distance_outside_map, ground_height
from shared.world import GRID_HEIGHT, GRID_WIDTH

HORIZON = 150  # tiles


@dataclass(frozen=True)
class Tide:
    """Where the water is now. The wave runs from the far corner of the map, (0, 0), toward the near one."""

    ebb: float = 0.0  # how much lower than usual the sea is
    front: float = -100.0  # how far the wave has come over the land, in tiles from the far corner
    sea_front: float = -100.0  # the same for the open sea beside the island: nothing stops it there
    ring: float = -100.0  # how far inland the water comes from the other shores
    crest: float = 0.0  # height of the wave
    swell: float = 0.0  # 1 = the flood stands high, 0 = the usual level
    second_front: float = -100.0  # of the second wave, which nothing stops
    second_crest: float = 0.0
    second_swell: float = 0.0


CALM = Tide()


class Sea(Entity):
    def __init__(self, parent: Entity, xs: list[float], zs: list[float]) -> None:
        """xs and zs: where the ground has its points, so that the water meets it exactly."""
        super().__init__(parent=parent)
        xs = [-HORIZON, *xs, xs[-1] + HORIZON]
        zs = [HORIZON, *zs, zs[-1] - HORIZON]
        self.usual = self._add_surface(xs, zs, is_everywhere=False)
        self.flooding = self._add_surface(xs, zs, is_everywhere=True)
        self.show(CALM)

    def _add_surface(self, xs: list[float], zs: list[float], is_everywhere: bool) -> Entity:
        def openness(x: float, z: float) -> float:
            return (distance_outside_map(x, z) - 5) / (BEACH - 5)

        return add_water(self, xs, zs, ground_height, openness, is_everywhere)

    def show(self, tide: Tide) -> None:
        self.tide = tide
        set_enabled(self.usual, tide == CALM)
        set_enabled(self.flooding, tide != CALM)
        show_tide(self, tide)

    def height_at(self, x: float, z: float) -> float:
        return water_height(self.tide, x, z)


def add_water(
    parent: Entity, xs: list[float], zs: list[float], bed: Callable[[float, float], float],
    openness: Callable[[float, float], float], is_everywhere: bool = False, is_fresh: bool = False,
) -> Entity:
    """The surface of water over the ground, whose height is bed(x, z).

    openness(x, z): 1 = the open sea, always dark and deep. is_everywhere: also where the ground is higher.
    is_fresh: where it is shallow, it is the clear brown water of a stream.
    """
    def point(x: float, z: float):
        return WATER_LEVEL, Vec3(0, 1, 0), Vec4(bed(x, z), min(max(openness(x, z), 0), 1), float(is_fresh and x - z > 10), 1)

    def is_under_land(beds: list[Vec4]) -> bool:
        return not is_everywhere and all(bed.x >= WATER_LEVEL and bed.y == 0 for bed in beds)

    water = Entity(parent=parent, shader=water_shader, model=surface_mesh(xs, zs, point, is_under_land))
    # Usual see-through things do not tell how far they are. The water must: soft shadows lie on it, see picture.py.
    water.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOneMinusIncomingAlpha))
    water.setBin("transparent", 0)
    water.hide(SUN_VIEW)
    return water


def show_tide(water: Entity, tide: Tide) -> None:
    water.setShaderInput("tide", (tide.ebb, tide.front, tide.sea_front, tide.ring))
    water.setShaderInput("wave", (tide.crest, tide.swell))
    water.setShaderInput("second", Vec3(tide.second_front, tide.second_crest, tide.second_swell))


def curve(cross: float) -> float:
    """The front of a wave is never straight. cross: tiles sideways."""
    return 1.5 * sin(cross * 0.35 + 1.0) + 0.8 * sin(cross * 0.9) + 0.3 * sin(cross * 2.1 + 2.0)


def water_height(tide: Tide, x: float, z: float) -> float:
    along, cross = (x - z) / sqrt(2), (x + z) / sqrt(2)
    inland = min(x, GRID_WIDTH - x, -z, GRID_HEIGHT + z)  # negative outside the map
    behind = tide.front + curve(cross) - along  # how far behind the front this place is
    behind_ring = min(tide.sea_front + curve(cross) - along, tide.ring + 0.5 * curve(cross) - inland)
    on_land = _smooth((inland + 7) / 6)
    rises = max(
        _rise(behind, tide.crest, tide.swell) * on_land,
        _rise(behind_ring, tide.crest * (1 - 0.6 * on_land), tide.swell),
        _rise(tide.second_front + curve(cross + 4) - along, tide.second_crest, tide.second_swell),
    )
    return WATER_LEVEL - tide.ebb * (1 - _smooth(max(behind, behind_ring) / WAVE_STEEP)) + rises


def _rise(behind: float, crest: float, swell: float) -> float:
    if behind <= 0:
        return 0.0
    body = swell * (WAVE_OVER_LAND + WAVE_DEEPER * min(behind / 9, 1))
    return _smooth(behind / WAVE_STEEP) * (body + crest * exp(-behind / 2.6))


def _smooth(part: float) -> float:
    part = min(max(part, 0), 1)
    return part * part * (3 - 2 * part)

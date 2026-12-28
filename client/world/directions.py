"""Turning long things: where a shaft or a blade points."""
from math import acos, atan2, degrees, hypot, radians, sin

from ursina import Vec3, clamp


def turn_toward(way: Vec3, wanted: Vec3, most: float) -> Vec3:
    """Turn a direction toward another one, but not by more than this many degrees."""
    angle = degrees(acos(clamp(way.dot(wanted), -1, 1)))
    if angle <= most:
        return wanted
    # Along the shortest arc. Exactly opposite directions have no shortest one, so go over the top.
    if angle > 179:
        wanted, angle = Vec3(0, 1, 0), 90
    part, whole = radians(most), radians(angle)
    return ((way * sin(whole - part) + wanted * sin(part)) / sin(whole)).normalized()


def rotation_along(way: Vec3) -> tuple[float, float, float]:
    """How to turn something that stands upright, so that it points this way."""
    return degrees(atan2(hypot(way.x, way.z), way.y)), degrees(atan2(way.x, way.z)), 0

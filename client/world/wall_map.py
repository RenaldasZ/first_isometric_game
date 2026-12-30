"""A picture of the walls of the labyrinth, so that shaders know where the light of a torch cannot come."""
from array import array
from math import hypot

from panda3d.core import SamplerState, Texture
from ursina import scene

from shared.labyrinth import DOORWAY, PILLARS, is_wall
from shared.world import GRID_HEIGHT, GRID_WIDTH

DOTS = 4  # in one tile, along each side
DEEPEST, FARTHEST = -0.5, 1.0  # tiles: black and white in the picture; shaders.py knows them too
PILLAR_RADIUS = 0.36


def make_wall_map() -> Texture:
    """Every dot says how far the nearest wall is. Inside a wall the number is negative."""
    walls = {(x, y) for x in range(-1, GRID_WIDTH + 1) for y in range(-1, GRID_HEIGHT + 1) if is_wall(x, y) and (x, y) not in DOORWAY}
    pixels = array("B")
    for row in reversed(range(GRID_HEIGHT * DOTS)):  # pictures begin at the bottom
        for column in range(GRID_WIDTH * DOTS):
            away = _distance_to_wall((column + 0.5) / DOTS, (row + 0.5) / DOTS, walls)
            pixels.append(round(255 * (min(max(away, DEEPEST), FARTHEST) - DEEPEST) / (FARTHEST - DEEPEST)))
    texture = Texture("walls")
    texture.setup2dTexture(GRID_WIDTH * DOTS, GRID_HEIGHT * DOTS, Texture.T_unsigned_byte, Texture.F_red)
    texture.setRamImage(pixels.tobytes())
    texture.setMinfilter(SamplerState.FT_linear)
    texture.setMagfilter(SamplerState.FT_linear)
    texture.setWrapU(SamplerState.WM_clamp)
    texture.setWrapV(SamplerState.WM_clamp)
    return texture


def _distance_to_wall(x: float, y: float, walls: set[tuple[int, int]]) -> float:
    here = int(x), int(y)
    is_inside = here in walls
    away = FARTHEST
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            tile = here[0] + i, here[1] + j
            if (tile in walls) != is_inside:  # the nearest point of that tile
                away = min(away, hypot(x - min(max(x, tile[0]), tile[0] + 1), y - min(max(y, tile[1]), tile[1] + 1)))
    if is_inside:
        return -away
    return min(away, *(hypot(x - a - 0.5, y - b - 0.5) - PILLAR_RADIUS for a, b in PILLARS))


def stop_light(are_there_walls: bool) -> None:
    """From now on the lamps shine only where the walls of the labyrinth let them, or everywhere again."""
    scene.setShaderInput("walled", float(are_there_walls))

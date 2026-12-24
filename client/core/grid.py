"""Conversion between map tiles and isometric screen coordinates, and tile drawing."""
from math import floor

import pygame

from client.config import TILE_HEIGHT, TILE_WIDTH
from shared.world import Tile

HALF_WIDTH = TILE_WIDTH // 2
HALF_HEIGHT = TILE_HEIGHT // 2


def cart_to_iso(x: float, y: float) -> tuple[float, float]:
    """Return the top corner of a tile."""
    return (x - y) * HALF_WIDTH, (x + y) * HALF_HEIGHT


def iso_to_cart(iso_x: float, iso_y: float) -> Tile:
    """Return the tile containing a point."""
    x = (iso_x / HALF_WIDTH + iso_y / HALF_HEIGHT) / 2
    y = (iso_y / HALF_HEIGHT - iso_x / HALF_WIDTH) / 2
    return floor(x), floor(y)


def draw_tile(
    screen: pygame.Surface, x: float, y: float, color: tuple[int, int, int], line_width: int = 0
) -> None:
    """Draw a tile whose top corner is at (x, y); line_width 0 fills it."""
    points = [
        (x, y),
        (x + HALF_WIDTH, y + HALF_HEIGHT),
        (x, y + TILE_HEIGHT),
        (x - HALF_WIDTH, y + HALF_HEIGHT),
    ]
    pygame.draw.polygon(screen, color, points, line_width)

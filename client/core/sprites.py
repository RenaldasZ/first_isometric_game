from pathlib import Path

import pygame

from client.config import SPRITE_SIZE
from shared.world import DIRECTIONS, Direction

Sprites = dict[Direction, pygame.Surface]


def load_sprites(directory: Path) -> Sprites:
    """Load one character image per direction (t_<direction>.png)."""
    return {
        direction: pygame.transform.smoothscale(
            pygame.image.load(directory / f"t_{direction}.png").convert_alpha(), SPRITE_SIZE
        )
        for direction in DIRECTIONS
    }

from collections.abc import Callable

import pygame

from client.core.pathfinding import find_path
from client.core.player import Player
from shared.world import DIRECTION_VECTORS, Direction, Tile, in_bounds

VECTOR_DIRECTIONS = {vector: direction for direction, vector in DIRECTION_VECTORS.items()}


class InputHandler:
    """Turns keyboard and mouse input into the player's next step."""

    def __init__(self) -> None:
        self._path: list[Direction] = []
        self._goal: Tile | None = None
        self._mouse_held = False

    def next_step(
        self,
        events: list[pygame.event.Event],
        player: Player,
        tile_at: Callable[[tuple[int, int]], Tile],
    ) -> Direction | None:
        """Return the direction to move in now, or None. tile_at maps a screen point to a tile."""
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._mouse_held = True
                self._goal = None
                self._walk_to(tile_at(event.pos), player)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._mouse_held = False

        key_direction = self._keyboard_direction()
        if key_direction:
            # The keyboard cancels click-to-move.
            self._path.clear()
            self._mouse_held = False
        elif self._mouse_held:
            self._walk_to(tile_at(pygame.mouse.get_pos()), player)

        if player.is_moving:
            return None
        if key_direction:
            return key_direction
        return self._path.pop(0) if self._path else None

    def reset(self) -> None:
        """Forget the current path, e.g. when the connection is lost."""
        self._path.clear()
        self._mouse_held = False

    def _walk_to(self, goal: Tile, player: Player) -> None:
        if goal != self._goal and in_bounds(goal):
            self._goal = goal
            self._path = find_path(player.tile, goal)

    @staticmethod
    def _keyboard_direction() -> Direction | None:
        keys = pygame.key.get_pressed()
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        return VECTOR_DIRECTIONS.get((dx, dy))

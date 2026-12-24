from client.core.pathfinding import find_path
from client.core.player import Player
from shared.world import DIRECTION_VECTORS, Direction, Tile

VECTOR_DIRECTIONS = {vector: direction for direction, vector in DIRECTION_VECTORS.items()}


class MoveControls:
    """Turns keyboard and mouse input into the player's next step."""

    def __init__(self) -> None:
        self._path: list[Direction] = []
        self._goal: Tile | None = None
        self._mouse_held = False

    def press(self, tile: Tile | None, player: Player) -> None:
        """Mouse pressed: walk to the tile, and follow the mouse until it is released."""
        self._mouse_held = True
        self._goal = None
        self._walk_to(tile, player)

    def release(self) -> None:
        self._mouse_held = False

    def reset(self) -> None:
        """Forget the current path, e.g. when the connection is lost."""
        self._path.clear()
        self._mouse_held = False

    def next_step(self, player: Player, keys: Tile, hovered: Tile | None) -> Direction | None:
        """Return the direction to move in now, or None.

        keys is the (dx, dy) held on the keyboard; hovered is the tile under the mouse.
        """
        key_direction = VECTOR_DIRECTIONS.get(keys)
        if key_direction:
            self.reset()  # the keyboard cancels click-to-move
        elif self._mouse_held:
            self._walk_to(hovered, player)

        if not player.is_ready_for_step:
            return None
        if key_direction:
            return key_direction
        return self._path.pop(0) if self._path else None

    def _walk_to(self, goal: Tile | None, player: Player) -> None:
        if goal is not None and goal != self._goal:
            self._goal = goal
            self._path = find_path(player.tile, goal)

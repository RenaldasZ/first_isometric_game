from client.core.unit import Unit
from shared.pathfinding import find_path
from shared.units import in_reach
from shared.world import DIRECTION_VECTORS, Direction, Tile

VECTOR_DIRECTIONS = {vector: direction for direction, vector in DIRECTION_VECTORS.items()}


class MoveControls:
    """Turns keyboard and mouse input into the player's next step and attack target."""

    def __init__(self) -> None:
        self.target: Unit | None = None  # the enemy we clicked: walk to it and keep attacking
        self._path: list[Direction] = []
        self._goal: Tile | None = None
        self._mouse_held = False

    def press(self, tile: Tile | None, player: Unit) -> None:
        """Mouse pressed on the ground: walk there, and follow the mouse until it is released."""
        self.reset()
        self._mouse_held = True
        self._walk_to(tile, player)

    def go_to(self, tile: Tile, player: Unit) -> None:
        """Walk there, or as close as possible, without following the mouse."""
        self.reset()
        self._walk_to(tile, player)

    def press_enemy(self, enemy: Unit) -> None:
        """Mouse pressed on an enemy."""
        self.reset()
        self.target = enemy

    def release(self) -> None:
        self._mouse_held = False

    def reset(self) -> None:
        """Forget the current path and target, e.g. when the connection is lost."""
        self.target = None
        self._path = []
        self._goal = None
        self._mouse_held = False

    def next_step(self, player: Unit, keys: Tile, hovered: Tile | None) -> Direction | None:
        """Return the direction to move in now, or None.

        keys is the (dx, dy) held on the keyboard; hovered is the tile under the mouse.
        """
        key_direction = VECTOR_DIRECTIONS.get(keys)
        if key_direction:
            self.reset()  # the keyboard cancels click-to-move
        elif self.target:
            self._follow_target(player)
        elif self._mouse_held:
            self._walk_to(hovered, player)

        if not player.is_ready_for_step:
            return None
        if key_direction:
            return key_direction
        return self._path.pop(0) if self._path else None

    def _follow_target(self, player: Unit) -> None:
        if not self.target.is_alive:
            self.reset()
        elif in_reach(player.kind, player.tile, self.target.tile):
            self._path = []
            self._goal = None
        else:
            self._walk_to(self.target.tile, player)

    def _walk_to(self, goal: Tile | None, player: Unit) -> None:
        if goal is not None and goal != self._goal:
            self._goal = goal
            self._path = find_path(player.tile, goal)

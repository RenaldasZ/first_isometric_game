"""How much room a sheep takes. It is longer than one tile, and nobody can walk through it."""
from shared.world import DIRECTION_VECTORS, Direction, Tile


def body_of(tile: Tile, direction: Direction) -> frozenset[Tile]:
    """The tile where its middle is, the one under its head and the one under its tail."""
    x, y = tile
    dx, dy = DIRECTION_VECTORS[direction]
    return frozenset({tile, (x + dx, y + dy), (x - dx, y - dy)})

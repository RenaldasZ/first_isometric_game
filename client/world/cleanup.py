"""Showing, hiding and removing things."""
from ursina import Entity, destroy


def destroy_all(entity: Entity) -> None:
    """Destroy an entity together with everything attached to it.

    Ursina's own destroy() only takes the children off the screen. They would stay in memory,
    and invisible buttons would still react to clicks and keys.
    """
    for child in list(entity.children):
        destroy_all(child)
    destroy(entity)


def set_enabled(entity: Entity, wanted: bool) -> None:
    """The same as entity.enabled = wanted, but costs nothing when it already is so."""
    if entity.enabled != wanted:
        entity.enabled = wanted

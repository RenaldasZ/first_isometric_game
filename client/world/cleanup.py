"""Showing, hiding and removing things."""
from panda3d.core import NodePath
from ursina import Entity, destroy


def destroy_all(entity: Entity) -> None:
    """Destroy an entity together with everything attached to it.

    Ursina's own destroy() only takes the children off the screen. They would stay in memory,
    and invisible buttons would still react to clicks and keys.
    """
    for child in list(entity.children):
        destroy_all(child)
    destroy(entity)


def set_shown(entity: Entity, wanted: bool) -> None:
    """Leave it out of the picture together with everything attached to it, whatever is enabled there."""
    if wanted:
        NodePath.show(entity)  # some of our own classes have another show()
    else:
        NodePath.hide(entity)


def let_rest(entity: Entity) -> None:
    """It and everything attached to it: Ursina need not ask it in every frame if it has something to do."""
    for part in (entity, *entity.children):
        if part is not entity:
            let_rest(part)
        elif not hasattr(part, "update") and not hasattr(part, "input") and not part.scripts:
            part.ignore = True


def set_enabled(entity: Entity, wanted: bool) -> None:
    """The same as entity.enabled = wanted, but costs nothing when it already is so."""
    if entity.enabled != wanted:
        entity.enabled = wanted

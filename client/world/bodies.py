"""The animated 3D bodies of characters. The model is made by tools/convert_hero.py."""
from direct.actor.Actor import Actor
from panda3d.core import Filename

from client.config import HERO_MODEL
from client.world.looks import ALL_PARTS
from client.world.shaders import character_shader

# Making a body takes longer than drawing two frames. So when someone dies or leaves,
# the body is kept here for the next one who wears the same parts.
_spare: dict[tuple[str, ...], list[Actor]] = {}


def take_body(wears: tuple[str, ...]) -> Actor:
    """wears says which parts of the model to keep, see looks.py."""
    if _spare.get(wears):
        return _spare[wears].pop()
    body = Actor(Filename.fromOsSpecific(str(HERO_MODEL)))
    for part in ALL_PARTS.difference(wears):
        body.find(f"**/{part}").removeNode()
    body.setAttrib(character_shader)
    body.setTwoSided(True)
    body.setH(180)  # the model itself faces -z
    body.enableBlend()  # several animations play at once
    return body


def put_away(body: Actor, wears: tuple[str, ...]) -> None:
    body.stop()
    for animation in body.getAnimNames():
        body.setControlEffect(animation, 0.0)
    body.detachNode()
    _spare.setdefault(wears, []).append(body)


def follow_joint(body: Actor, joint: str):
    """An empty node that moves together with a joint. Give it back with let_go."""
    return body.exposeJoint(None, "modelRoot", f"mixamorig:{joint}")


def let_go(body: Actor, joint: str, node) -> None:
    body.stopJoint("modelRoot", f"mixamorig:{joint}")
    node.removeNode()

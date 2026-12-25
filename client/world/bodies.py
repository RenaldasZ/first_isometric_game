"""The animated 3D bodies of characters. The models are made by tools/convert_hero.py and convert_heroine.py."""
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import Filename

from client.world.looks import ALL_PARTS, MODELS, Look, look_of
from client.world.shaders import character_shader
from shared.profile import Profile

# Making a body takes longer than drawing two frames. So when someone dies or leaves,
# the body is kept here for the next one who has the same model and wears the same parts.
_spare: dict[tuple[Path, tuple[str, ...]], list[Actor]] = {}


def take_body(look: Look) -> Actor:
    spare = _spare.get((look.model, look.wears))
    if spare:
        return spare.pop()
    body = Actor(Filename.fromOsSpecific(str(look.model)))
    for part in ALL_PARTS.difference(look.wears):
        body.findAllMatches(f"**/{part}").detach()
    body.setAttrib(character_shader)
    body.setTwoSided(True)
    body.setH(180)  # the model itself faces -z
    body.enableBlend()  # several animations play at once
    return body


def prepare_bodies() -> None:
    """Read every model before the game starts. Later it would stop the picture when someone joins."""
    for gender in MODELS:
        look = look_of("player", Profile("", gender=gender))
        put_away(take_body(look), look)


def put_away(body: Actor, look: Look) -> None:
    body.stop()
    for animation in body.getAnimNames():
        body.setControlEffect(animation, 0.0)
    body.detachNode()
    _spare.setdefault((look.model, look.wears), []).append(body)


def follow_joint(body: Actor, joint: str):
    """An empty node that moves together with a joint. Give it back with let_go."""
    return body.exposeJoint(None, "modelRoot", f"mixamorig:{joint}")


def let_go(body: Actor, joint: str, node) -> None:
    body.stopJoint("modelRoot", f"mixamorig:{joint}")
    node.removeNode()

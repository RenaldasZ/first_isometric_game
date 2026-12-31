"""The animated 3D bodies of characters. The models are made by tools/convert_hero.py and convert_heroine.py."""
import builtins
from pathlib import Path

from direct.actor.Actor import Actor
from gltf import _converter
from panda3d.core import BoundingSphere, Filename, Point3, TransparencyAttrib
from ursina import Vec3

from client.world.looks import ALL_PARTS, MODELS, Look, look_of
from client.world.shaders import character_shader
from shared.profile import Profile
from shared.units import Kind


REACHES = 2.6  # meters from the middle of the body, also with wings


def _part_between(now: float, before: float, after: float) -> float:
    """How far `now` is between two moments: 0 = before, 1 = after."""
    return min(max((now - before) / (after - before), 0.0), 1.0)


# The library that reads the models has a mistake here (panda3d-gltf 1.3.0): it always answers at least 1.
# Because of it some frames of every movement were repeated and others were lost.
_converter.get_lerp_factor = _part_between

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
    for part in ("tunic", "veil"):  # their edge is cut by the shader, so smooth edges need its help
        for cloth in body.findAllMatches(f"**/{part}"):
            cloth.setTransparency(TransparencyAttrib.MMultisample)
    # Panda thinks that everybody stands with arms down, and does not draw parts that would then be outside the screen.
    body.node().setBounds(BoundingSphere(Point3(0, 0.9, 0), REACHES))
    body.node().setFinal(True)
    body.setBlend(animBlend=True, frameBlend=True)  # several animations at once, smooth between their frames
    return body


def make_person(look: Look) -> Actor:
    """A body in its colors, for those who are simpler than a Character."""
    body = take_body(look)
    body.setAttrib(character_shader)
    colors = {"skin": look.skin, "cloth": look.cloth, "trim": look.trim, "mantle": look.mantle or look.cloth, "hair": look.hair, "eye": look.eyes}
    for part, paint in colors.items():
        body.setShaderInput(f"{part}_color", Vec3(*paint))
    for name, value in (("flash", 0.0), ("walking", 0.0), ("trim_shine", look.trim_shine), ("rough_skin", float(look.has_rough_skin))):
        body.setShaderInput(name, value)
    return body


def send_to_graphics_card(body: Actor) -> None:
    """Otherwise it happens in the first frame with this body, and that frame takes much longer."""
    window = getattr(builtins.base, "win", None)
    if window:  # tests have none
        body.prepareScene(window.getGsg())


def prepare_bodies() -> None:
    """Read every model before the game starts. Later it would stop the picture when someone joins."""
    for gender in MODELS:
        _prepare(look_of("player", Profile("", gender=gender)))


def prepare_body(kind: Kind) -> None:
    """The same for one who is met later."""
    _prepare(look_of(kind, None))


def _prepare(look: Look) -> None:
    body = take_body(look)
    send_to_graphics_card(body)
    put_away(body, look)


def show_moment(body: Actor, animation: str, seconds: float) -> None:
    """Move the body to this moment of an animation, at its normal speed.

    An animation that plays by itself goes on a little when it is drawn. In a quick blow that is enough
    for the weapon to fly behind the hands.
    """
    control = body.getAnimControl(animation)
    control.pose(min(seconds * control.getFrameRate(), control.getNumFrames() - 1))
    body.update(force=True)


def put_away(body: Actor, look: Look) -> None:
    body.stop()
    for animation in body.getAnimNames():
        body.setControlEffect(animation, 0.0)
    body.detachNode()
    _spare.setdefault((look.model, look.wears), []).append(body)


def follow_joint(body: Actor, joint: str):
    """An empty node that moves together with a joint. Give it back with let_go."""
    return body.exposeJoint(None, "modelRoot", f"mixamorig:{joint}")


def loop(body: Actor, animation: str) -> None:
    """Repeat a movement. If its last frame is the same as the first one, it is left out."""
    last = body.getNumFrames(animation) - 1
    body.loop(animation, fromFrame=0, toFrame=last if animation.startswith("walk") else last - 1)


def let_go(body: Actor, joint: str, node) -> None:
    body.stopJoint("modelRoot", f"mixamorig:{joint}")
    node.removeNode()

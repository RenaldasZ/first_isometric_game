import time

from panda3d.core import DepthTestAttrib, NodePath
from ursina import Entity, Text, Vec3, camera, color, destroy, scene

from client.ui.lettering import TITLE_FONT
from client.world.cleanup import set_enabled

WIDTH, HEIGHT = 0.9, 0.09
NUMBER_TIME = 0.9  # seconds a number stays visible
NUMBER_WIDTH = 0.65
FREE_AFTER = 0.4  # seconds until a number rises so high that a new one fits under it

_new_numbers: list[tuple[float, Vec3]] = []  # when and where the latest numbers appeared


def keep_on_top(node: NodePath, order: int) -> None:
    """Draw after everything else, so trees and characters never cover it."""
    node.setBin("fixed", order)
    node.setAttrib(DepthTestAttrib.make(DepthTestAttrib.M_always))
    node.setDepthWrite(True)  # otherwise the soft shadows of what is behind would fall on it, see client/ui/picture.py


class HealthBar:
    """A small bar above a unit's head, always turned to the camera."""

    def __init__(self, hex_color: str) -> None:
        self.back = Entity(
            parent=scene, model="quad", color=color.rgba(0.05, 0.04, 0.03, 0.8),
            scale=(WIDTH + 0.05, HEIGHT + 0.05), rotation=camera.rotation,
        )
        self.fill = Entity(
            parent=scene, model="quad", color=color.hex(hex_color), origin=(-0.5, 0),
            rotation=camera.rotation,
        )
        keep_on_top(self.back, 10)
        keep_on_top(self.fill, 11)

    def refresh(self, is_visible: bool, position: Vec3, share: float) -> None:
        """share is how full the bar is, from 0 to 1."""
        set_enabled(self.back, is_visible)
        set_enabled(self.fill, is_visible)
        if is_visible:
            self.back.position = position
            self.fill.position = position - camera.right * (WIDTH / 2)
            self.fill.scale = (WIDTH * share, HEIGHT)

    def remove(self) -> None:
        destroy(self.back)
        destroy(self.fill)


def show_number(position: Vec3, text: str, hex_color: str, side: float, size: float = 11) -> None:
    """Let a number rise from a unit that lost or got HP. side moves it right (or left, if negative)."""
    position = position + camera.right * side
    # When two players hit together, the second number stands beside the first one.
    now = time.monotonic()
    _new_numbers[:] = [(shown, place) for shown, place in _new_numbers if now - shown < FREE_AFTER]
    while any((place - position).length() < NUMBER_WIDTH * 0.9 for _, place in _new_numbers):
        position += camera.right * (NUMBER_WIDTH if side >= 0 else -NUMBER_WIDTH)
    _new_numbers.append((now, position))
    number = Text(
        text=text, parent=scene, position=position, rotation=camera.rotation,
        origin=(0, 0), scale=size, color=color.hex(hex_color), font=TITLE_FONT,
    )
    keep_on_top(number, 20)
    number.animate_position(position + Vec3(0, 0.8, 0), duration=NUMBER_TIME)
    number.fade_out(delay=NUMBER_TIME * 0.5, duration=NUMBER_TIME * 0.5)
    destroy(number, delay=NUMBER_TIME)

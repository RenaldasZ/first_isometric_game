from panda3d.core import NodePath
from ursina import Entity, Text, Vec3, camera, color, destroy, scene

from client.world.cleanup import set_enabled

WIDTH, HEIGHT = 0.9, 0.09
DAMAGE_TIME = 0.9  # seconds a damage number stays visible


def keep_on_top(node: NodePath, order: int) -> None:
    """Draw after everything else, so trees and characters never cover it."""
    node.setBin("fixed", order)
    node.setDepthTest(False)
    node.setDepthWrite(False)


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


def show_damage(position: Vec3, amount: int, hex_color: str, side: float) -> None:
    """Let a number rise from a unit that was hit. side moves it right (or left, if negative)."""
    position = position + camera.right * side
    number = Text(
        text=str(amount), parent=scene, position=position, rotation=camera.rotation,
        origin=(0, 0), scale=13, color=color.hex(hex_color),
    )
    keep_on_top(number, 20)
    number.animate_position(position + Vec3(0, 0.8, 0), duration=DAMAGE_TIME)
    number.fade_out(delay=DAMAGE_TIME * 0.5, duration=DAMAGE_TIME * 0.5)
    destroy(number, delay=DAMAGE_TIME)

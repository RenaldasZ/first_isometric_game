from math import atan2, degrees

from direct.actor.Actor import Actor
from panda3d.core import Filename, TransparencyAttrib
from ursina import Entity, Vec3, clamp, color, time

from client.config import GOLD_COLOR, HERO_MODEL, PLAYER_SPEED
from client.core.player import Player
from client.world.shaders import character_shader, plain_shader
from client.world.shapes import lathe, lit_shape, ring, to_3d
from shared.world import DIRECTION_VECTORS

WALK_ANIMATION_SPEED = 1.8  # tiles per second at which the feet do not slide
TRIDENT_HEIGHT = 0.97  # center of the shaft, so its end just clears the ground


class Hero(Entity):
    """The 3D character of one player. The model is made by tools/convert_hero.py."""

    def __init__(self, player: Player, ring_color: str) -> None:
        super().__init__()
        self.player = player

        self.body = Actor(Filename.fromOsSpecific(str(HERO_MODEL)))
        self.body.reparentTo(self)
        self.body.setAttrib(character_shader)
        self.body.setH(180)  # the model itself faces -z

        # Play both animations all the time and choose how much of each one is visible.
        self.body.enableBlend()
        self.body.setPlayRate(PLAYER_SPEED / WALK_ANIMATION_SPEED, "walk")
        self.body.loop("walk")
        self.body.loop("idle")
        self.walk_amount = 0.0  # 0 = standing, 1 = walking

        self.hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:RightHandMiddle1")
        self.trident = self._make_trident()

        # A ring on the ground tells players apart.
        self.ring = Entity(
            parent=self, model=ring(0.38, 0.43), color=color.hex(ring_color), y=0.02,
            double_sided=True, alpha=0.8,
        )
        self.ring.setTransparency(TransparencyAttrib.MAlpha)

        self.rotation_y = self._wanted_rotation()

    def _make_trident(self) -> Entity:
        trident = Entity(parent=self, shader=plain_shader, color=color.white)
        shaft = lathe([(0.016, -0.95), (0.018, 0), (0.016, 0.80), (0.030, 0.82), (0.030, 0.86), (0, 0.88)], 12)
        lit_shape(trident, shaft, GOLD_COLOR)
        lit_shape(trident, "cube", GOLD_COLOR, (0, 0.88, 0), (0.25, 0.025, 0.025))
        for x, length in ((-0.12, 0.24), (0, 0.32), (0.12, 0.24)):
            prong = lathe([(0.013, 0), (0.013, length * 0.6), (0.030, length * 0.62), (0, length)], 10)
            lit_shape(trident, prong, GOLD_COLOR, (x, 0.88, 0))
        trident.combine(include_normals=True)  # one object is much faster to draw than five
        trident.set_shader_input("shine", 0.5)
        trident.double_sided = True
        return trident

    def refresh(self) -> None:
        """Move, turn and animate the character to match its player."""
        self.position = to_3d(*self.player.position)

        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        self.rotation_y += turn * min(1, time.dt * 15)

        change = time.dt * 8
        self.walk_amount += clamp(self.player.is_moving - self.walk_amount, -change, change)
        self.body.setControlEffect("walk", self.walk_amount)
        self.body.setControlEffect("idle", 1 - self.walk_amount)

        # The trident follows the hand but stays upright.
        hand = self.getRelativePoint(self.hand, (0, 0, 0))
        self.trident.position = Vec3(hand[0], TRIDENT_HEIGHT, hand[2])

    def remove(self) -> None:
        self.body.cleanup()
        self.body.removeNode()

    def _wanted_rotation(self) -> float:
        dx, dy = DIRECTION_VECTORS[self.player.direction]
        return degrees(atan2(dx, -dy))

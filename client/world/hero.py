from math import atan2, degrees

from direct.actor.Actor import Actor
from panda3d.core import Filename
from ursina import Entity, Vec3, clamp, color, time
from ursina.shaders import lit_with_shadows_shader

from client.config import GOLD_COLOR, HERO_MODEL, PLAYER_SPEED
from client.core.player import Player
from client.world.animated_shader import make_animated_shader
from client.world.shapes import lit_shape, to_3d
from shared.world import DIRECTION_VECTORS

WALK_ANIMATION_SPEED = 1.8  # tiles per second at which the feet do not slide
TRIDENT_HEIGHT = 0.97  # center of the shaft, so its end just clears the ground


class Hero(Entity):
    """The 3D character of one player. The model is made by tools/convert_hero.py."""

    def __init__(self, player: Player, ring_color: str) -> None:
        super().__init__(shader=lit_with_shadows_shader)
        self.player = player

        self.body = Actor(Filename.fromOsSpecific(str(HERO_MODEL)))
        self.body.reparentTo(self)
        self.body.setAttrib(make_animated_shader())
        self.body.setH(180)  # the model itself faces -z

        # Play both animations all the time and choose how much of each one is visible.
        self.body.enableBlend()
        self.body.setPlayRate(PLAYER_SPEED / WALK_ANIMATION_SPEED, "walk")
        self.body.loop("walk")
        self.body.loop("idle")
        self.walk_amount = 0.0  # 0 = standing, 1 = walking

        self.hand = self.body.exposeJoint(None, "modelRoot", "mixamorig:RightHandMiddle1")
        self.trident = Entity(parent=self, shader=lit_with_shadows_shader)
        lit_shape(self.trident, "cube", GOLD_COLOR, (0, 0, 0), (0.04, 1.9, 0.04))
        lit_shape(self.trident, "cube", GOLD_COLOR, (0, 0.85, 0), (0.3, 0.04, 0.04))
        for x in (-0.13, 0, 0.13):
            lit_shape(self.trident, "cube", GOLD_COLOR, (x, 0.98, 0), (0.04, 0.26, 0.04))
        self.trident.combine(include_normals=True)  # one object is much faster to draw than five

        # A ring on the ground tells players apart.
        self.ring = Entity(
            parent=self, model="circle", color=color.hex(ring_color), rotation_x=90,
            y=0.03, scale=0.85,
        )

        self.rotation_y = self._wanted_rotation()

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

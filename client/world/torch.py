"""The torch in the hand of a player, and its light on the walls of the labyrinth."""
from math import floor, sin
from time import monotonic

from ursina import Entity, Vec3, camera, scene

from client.world.lantern import WARM, shine
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import fire_shader, plain_shader, wood_shader
from client.world.shapes import flat_square
from shared.labyrinth import is_wall

HEAD_AT = 0.30  # tiles from the hand to the middle of the burning end
FLAME_WIDE, FLAME_HIGH, GLOW_SIZE = 0.21, 0.40, 1.5
WOOD, CLOTH = (0.42, 0.28, 0.17), (0.10, 0.07, 0.05)
BRIGHT = 2.0  # so many times brighter than the lantern of Aithra
BENDS_BACK = 24  # degrees: the flame, when its owner runs


class Torch(Entity):
    """Its y goes along the shaft, and at height 0 the hand holds it."""

    def __init__(self, hand, figure: Entity) -> None:
        super().__init__(parent=figure)
        self.hand, self.figure = hand, figure
        shaft, head = MeshBuilder(), MeshBuilder()
        add_stick(shaft, [Vec3(0, -0.16, 0), Vec3(0, 0, 0), Vec3(0, HEAD_AT, 0)], [0.013, 0.0165, 0.019], WOOD, 10)
        ends = ((-0.075, 0.021), (-0.055, 0.034), (0.0, 0.041), (0.05, 0.036), (0.07, 0.020))
        add_stick(head, [Vec3(0, HEAD_AT + up, 0) for up, _ in ends], [wide for _, wide in ends], CLOTH, 12)
        Entity(parent=self, model=shaft.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.25)
        Entity(parent=self, model=head.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.0)
        self.flame = _fire(flat_square(FLAME_WIDE, FLAME_HIGH), figure, glow=0)
        self.glow = _fire(flat_square(GLOW_SIZE, GLOW_SIZE), figure, glow=1)
        self.place = Vec3(0, 0, 0)  # of the fire

    def burn(self, moving: float, way: Vec3) -> None:
        """Follow the hand. moving: 1 = its owner runs, and way is where."""
        self.position = Vec3(*self.figure.getRelativePoint(self.hand, (0, 0, 0)))
        self.setQuat(self.hand.getQuat(self.figure))
        self.place = Vec3(*scene.getRelativePoint(self, (0, HEAD_AT, 0)))
        self.flame.world_position = self.place - Vec3(0, 0.06, 0)
        self.flame.world_rotation = 0, camera.rotation_y, -BENDS_BACK * moving * way.dot(camera.right)
        self.glow.world_rotation = camera.rotation_x, camera.rotation_y, 0
        self.glow.world_position = self.place - camera.up * GLOW_SIZE / 2 - camera.forward * 0.3

    def light_up(self, middle: Vec3) -> None:
        """Only the torch of the player himself does so: see shine(). middle: of the player."""
        now = monotonic()
        # At a corner the hand may touch the wall. The light must stay before it.
        place = self.place
        for _ in range(4):
            if not is_wall(floor(place.x), floor(-place.z)):
                break
            place += (Vec3(middle.x, place.y, middle.z) - place) * 0.4
        shine(place + Vec3(0, 0.30, 0), WARM * BRIGHT * (1 + 0.05 * sin(now * 9) + 0.04 * sin(now * 14.3) + 0.03 * sin(now * 23.1)))


def _fire(model, parent: Entity, glow: float) -> Entity:
    fire = Entity(parent=parent, model=model, shader=fire_shader, double_sided=True)
    fire.set_shader_input("glow", glow)
    fire.setDepthWrite(False)
    fire.setBin("fixed", 6)
    fire.hide(SUN_VIEW)
    return fire

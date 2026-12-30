"""The torch in the hand of a player, and its light on the walls of the labyrinth."""
from math import floor, sin
from time import monotonic

from ursina import Entity, Vec3, camera, scene

from client.world.cleanup import set_enabled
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
BRONZE, LEANS = (0.52, 0.34, 0.16), 0.55  # of the ring on a wall; how far a torch leans from it
BENDS_BACK = 24  # degrees: the flame, when its owner runs


class Torch(Entity):
    """Its y goes along the shaft, and at height 0 the hand holds it."""

    def __init__(self, hand, figure: Entity) -> None:
        super().__init__(parent=figure)
        self.hand, self.figure = hand, figure
        _add_wood(self)
        self.flame = _fire(flat_square(FLAME_WIDE, FLAME_HIGH), figure, glow=0)
        self.glow = _fire(flat_square(GLOW_SIZE, GLOW_SIZE), figure, glow=1)
        self.place = Vec3(0, 0, 0)  # of the fire
        self.burning = 1.0  # the Minotaur can put it out, see asterius.py

    def burn(self, moving: float, way: Vec3) -> None:
        """Follow the hand. moving: 1 = its owner runs, and way is where."""
        self.position = Vec3(*self.figure.getRelativePoint(self.hand, (0, 0, 0)))
        self.setQuat(self.hand.getQuat(self.figure))
        self.place = Vec3(*scene.getRelativePoint(self, (0, HEAD_AT, 0)))
        self.flame.scale = max(self.burning, 0.01)
        self.glow.scale = max(self.burning ** 0.5, 0.01)
        self.flame.world_position = self.place - Vec3(0, 0.06, 0)
        self.flame.world_rotation = 0, camera.rotation_y, -BENDS_BACK * moving * way.dot(camera.right)
        self.glow.world_rotation = camera.rotation_x, camera.rotation_y, 0
        self.glow.world_position = self.place - camera.up * GLOW_SIZE * self.glow.scale_y / 2 - camera.forward * 0.3

    def light_up(self, middle: Vec3) -> None:
        """Only the torch of the player himself does so: see shine(). middle: of the player."""
        now = monotonic()
        # At a corner the hand may touch the wall. The light must stay before it.
        place = self.place
        for _ in range(4):
            if not is_wall(floor(place.x), floor(-place.z)):
                break
            place += (Vec3(middle.x, place.y, middle.z) - place) * 0.4
        shine(place + Vec3(0, 0.30, 0), WARM * BRIGHT * self.burning * (1 + 0.05 * sin(now * 9) + 0.04 * sin(now * 14.3) + 0.03 * sin(now * 23.1)))


class WallTorch(Entity):
    """In a bronze ring on a wall."""

    def __init__(self, parent: Entity, place: Vec3, away: Vec3) -> None:
        """away: from the wall."""
        super().__init__(parent=parent, position=place)
        leans = Vec3(away.x * LEANS, 1, away.z * LEANS).normalized()
        self.look_at(place + leans, axis=Vec3.up)
        _add_wood(self)
        ring = MeshBuilder()
        add_stick(ring, [Vec3(0, -0.02, 0), Vec3(0, 0.03, 0)], [0.034, 0.034], BRONZE, 12)
        Entity(parent=self, model=ring.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.4)
        fire = place + leans * HEAD_AT
        self.flame = _fire(flat_square(FLAME_WIDE * 1.3, FLAME_HIGH * 1.3), parent, glow=0)
        self.flame.position, self.flame.rotation_y = fire - Vec3(0, 0.07, 0), camera.rotation_y
        self.glow = _fire(flat_square(GLOW_SIZE * 1.4, GLOW_SIZE * 1.4), parent, glow=1)
        self.glow.position, self.glow.rotation = fire - camera.up * GLOW_SIZE * 0.7 - camera.forward * 0.3, camera.rotation

    def burn(self, amount: float) -> None:
        """0 = it is out."""
        for part in (self.flame, self.glow):
            set_enabled(part, amount > 0.02)
        self.flame.scale = max(amount, 0.01)
        self.glow.scale = 1.0
        self.glow.set_shader_input("glow", max(amount, 0.01))


def _add_wood(torch: Entity) -> None:
    shaft, head = MeshBuilder(), MeshBuilder()
    add_stick(shaft, [Vec3(0, -0.16, 0), Vec3(0, 0, 0), Vec3(0, HEAD_AT, 0)], [0.013, 0.0165, 0.019], WOOD, 10)
    ends = ((-0.075, 0.021), (-0.055, 0.034), (0.0, 0.041), (0.05, 0.036), (0.07, 0.020))
    add_stick(head, [Vec3(0, HEAD_AT + up, 0) for up, _ in ends], [wide for _, wide in ends], CLOTH, 12)
    Entity(parent=torch, model=shaft.build(), shader=wood_shader, double_sided=True).set_shader_input("grain_size", 0.25)
    Entity(parent=torch, model=head.build(), shader=plain_shader, double_sided=True).set_shader_input("shine", 0.0)


def _fire(model, parent: Entity, glow: float) -> Entity:
    fire = Entity(parent=parent, model=model, shader=fire_shader, double_sided=True)
    fire.set_shader_input("glow", glow)
    fire.setDepthWrite(False)
    fire.setBin("fixed", 6)
    fire.hide(SUN_VIEW)
    return fire

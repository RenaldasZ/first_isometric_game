"""The lantern that Aithra carries at night: a bronze cage with a small flame, and the light around it."""
from math import cos, pi, sin

from ursina import Entity, Vec3, camera, color, scene, time

from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import fire_shader, plain_shader
from client.world.shapes import flat_square, lathe

LENGTH = 0.36  # tiles from the hand to the bottom
FLAME_AT = 0.10  # height above the bottom
BRONZE = (0.52, 0.34, 0.16)
WARM = Vec3(2.7, 1.40, 0.58)  # the color of its light
SWINGS = 7  # degrees


class Lantern(Entity):
    """Its position is the place of the hand that holds it."""

    def __init__(self) -> None:
        super().__init__()
        mesh = MeshBuilder()
        for outline in (
            [(0, 0), (0.075, 0), (0.085, 0.012), (0.070, 0.032), (0, 0.036)],
            [(0.082, 0.205), (0.060, 0.235), (0.022, 0.262), (0.014, 0.285), (0, 0.288)],
        ):
            part = lathe(outline, 16)
            mesh.add([v - Vec3(0, LENGTH, 0) for v in part.vertices], list(part.normals),
                     [color.rgba(*BRONZE, 1)] * len(part.vertices), list(part.triangles))
        for i in range(6):  # thin bars around the flame
            place = Vec3(cos(pi * i / 3) * 0.070, -LENGTH, sin(pi * i / 3) * 0.070)
            add_stick(mesh, [place + Vec3(0, 0.03, 0), place + Vec3(0, 0.21, 0)], [0.005, 0.005], BRONZE, 5)
        ring = [Vec3(sin(pi * i / 6) * 0.045, -0.040 - cos(pi * i / 6) * 0.040, 0) for i in range(13)]
        for start, end in zip(ring, ring[1:]):
            add_stick(mesh, [start, end], [0.006, 0.006], BRONZE, 5)
        self.cage = Entity(parent=self, model=mesh.build(), shader=plain_shader, double_sided=True)
        self.cage.set_shader_input("shine", 0.5)
        self.cage.hide(SUN_VIEW)
        flame_place = Vec3(0, FLAME_AT - LENGTH - 0.055, 0)
        self._add_light(flat_square(0.10, 0.16), glow=0, position=flame_place, rotation_y=camera.rotation_y)
        toward = camera.rotation_x, camera.rotation_y
        size = 0.9  # of the soft light around it
        self._add_light(
            flat_square(size, size), glow=1, rotation=(*toward, 0),
            position=Vec3(0, FLAME_AT - LENGTH, 0) - camera.up * size / 2 - camera.forward * 0.2,
        )

    def _add_light(self, model, glow: float, **place) -> None:
        light = Entity(parent=self, model=model, shader=fire_shader, double_sided=True, **place)
        light.set_shader_input("glow", glow)
        light.setDepthWrite(False)
        light.setBin("fixed", 6)
        light.hide(SUN_VIEW)

    def hang(self, hand: Vec3) -> None:
        """Hold it at this place. It always hangs straight down and swings a little."""
        self.position = hand
        self.cage.rotation = (SWINGS * sin(time.monotonic() * 2.3), 0, SWINGS * sin(time.monotonic() * 1.7))
        shine(hand - Vec3(0, LENGTH - FLAME_AT, 0), WARM * (0.94 + 0.06 * sin(time.monotonic() * 9)))


def shine(place: Vec3, light: Vec3) -> None:
    """All shaders of the world read this. There is only one such light at a time: of Aithra, or the torch of the player. Black means none."""
    scene.setShaderInput("lantern_place", place)
    scene.setShaderInput("lantern_light", light)


def put_out() -> None:
    shine(Vec3(0, 0, 0), Vec3(0, 0, 0))

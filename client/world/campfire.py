import random
from math import cos, pi, sin

from ursina import Entity, Mesh, Vec3, camera, clamp, scene, time

from client.world.cleanup import set_enabled
from client.world.effects import STEAM, Flying
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.pieces import add_rock, add_stick
from client.world.shaders import fire_shader, stone_shader, wood_shader
from client.world.shapes import to_3d
from shared.world import FIRE_TILE, LOGS

FLAME_SIZE = (0.75, 1.05)
GLOW_SIZE = 3.4
GOES_OUT_IN = 0.5  # seconds


def _flat_square(width: float, height: float) -> Mesh:
    """Stands upright on its lower edge. Goes from -1 to 1 sideways and from 0 to 1 upward for the shader."""
    x = width / 2
    return Mesh(
        vertices=[Vec3(-x, 0, 0), Vec3(x, 0, 0), Vec3(x, height, 0), Vec3(-x, height, 0)],
        triangles=[0, 1, 2, 0, 2, 3], uvs=[(-1, 0), (1, 0), (1, 1), (-1, 1)],
    )


class Campfire(Entity):
    """A fire in a circle of stones, with logs to sit on."""

    def __init__(self) -> None:
        super().__init__(position=to_3d(*FIRE_TILE))
        scene.setShaderInput("burning", 1.0)
        rng = random.Random(9)
        stones, sticks = MeshBuilder(), MeshBuilder()
        for i in range(11):
            angle = 2 * pi * i / 11
            add_rock(stones, rng, Vec3(cos(angle) * 0.42, 0.05, sin(angle) * 0.42), 0.13, sides=9)
        for i in range(7):  # firewood leaning together
            angle = 2 * pi * i / 7 + 0.3
            foot = Vec3(cos(angle) * 0.30, 0.03, sin(angle) * 0.30)
            top = Vec3(-cos(angle) * 0.05, rng.uniform(0.30, 0.40), -sin(angle) * 0.05)
            add_stick(sticks, [foot, top], [0.045, 0.035], (0.30, 0.24, 0.20), 7)
        Entity(parent=self, model=stones.build(), shader=stone_shader, double_sided=True)
        wood = Entity(parent=self, model=sticks.build(), shader=wood_shader, double_sided=True)
        wood.set_shader_input("grain_size", 0.3)

        self.burning = 1.0  # 0 = water has put it out
        self.flames = self._add_light(_flat_square(*FLAME_SIZE), glow=0, position=(0, 0.04, 0), rotation_y=camera.rotation_y)
        self.glow = self._add_light(
            _flat_square(GLOW_SIZE, GLOW_SIZE), glow=1, position=(0, 0.025, -GLOW_SIZE / 2), rotation_x=90
        )
        for (x, y), is_along_x in LOGS:
            self._add_log(x, y, is_along_x)

    def refresh(self, water: float) -> None:
        """water: its height here. It puts the fire out."""
        wanted = float(water <= 0)
        if wanted == self.burning:
            return
        if self.burning == 1:
            for size in range(3):
                Flying(STEAM, self.position + Vec3(0, 0.2 * size, 0))
        change = time.dt / GOES_OUT_IN
        self._burn(clamp(self.burning + clamp(wanted - self.burning, -change, change), 0, 1))

    def relight(self) -> None:
        """At once as usual."""
        self._burn(1.0)

    def _burn(self, strength: float) -> None:
        self.burning = strength
        self.flames.scale_y = max(self.burning, 0.01)
        for light in (self.flames, self.glow):
            set_enabled(light, self.burning > 0)
        scene.setShaderInput("burning", self.burning)

    def _add_light(self, model: Mesh, glow: float, **place) -> Entity:
        light = Entity(parent=self, model=model, shader=fire_shader, double_sided=True, **place)
        light.set_shader_input("glow", glow)
        light.setDepthWrite(False)
        light.hide(SUN_VIEW)
        return light

    def _add_log(self, x: int, y: int, is_along_x: bool) -> None:
        """Two tiles long. Built standing, because the grain of the wood runs upward, and then laid down."""
        mesh = MeshBuilder()
        points = [Vec3(0.02 * sin(i * 2), (i / 6 - 0.5) * 1.7, 0) for i in range(7)]
        add_stick(mesh, points, [0.17, 0.165, 0.17, 0.16, 0.165, 0.155, 0.15], (0.60, 0.52, 0.43), 14)
        middle = to_3d(x + 0.5, y) if is_along_x else to_3d(x, y + 0.5)
        log = Entity(
            model=mesh.build(), shader=wood_shader, double_sided=True, position=middle + Vec3(0, 0.14, 0),
            rotation=(0, 0, 90) if is_along_x else (90, 0, 0),
        )
        log.set_shader_input("grain_size", 0.5)

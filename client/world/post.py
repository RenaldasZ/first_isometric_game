"""A thick post wrapped in straw, on which players learn to fight."""
import random
from math import cos, exp, pi, sin

from ursina import Entity, Vec3, time

from client.world.effects import STRAW, Flying
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import wood_shader
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.forest import POST_TILE

HEIGHT = 1.75  # tiles
STRAW_FROM, STRAW_TO = 0.55, 1.50
ROPES = (0.68, 1.02, 1.36)
SWING, SWING_SPEED, CALMS = 9, 19, 5.5  # degrees at the strongest blow, how quickly it swings, how soon it stops


class Post(Entity):
    def __init__(self) -> None:
        super().__init__(position=to_3d(*POST_TILE))
        rng = random.Random(8)
        wood = MeshBuilder()
        add_stick(
            wood, [Vec3(0, -0.2, 0), Vec3(0.01, 0.9, 0), Vec3(-0.01, HEIGHT, 0.01)], [0.105, 0.095, 0.085], (0.44, 0.36, 0.28), 12,
        )
        add_stick(wood, [Vec3(-0.01, HEIGHT, 0.01), Vec3(-0.01, HEIGHT + 0.02, 0.01)], [0.085, 0.01], (0.66, 0.56, 0.42), 12)
        for row in range(3):  # bundles of straw, one over another
            low = STRAW_FROM + (STRAW_TO - STRAW_FROM) * row / 3
            for i in range(46):
                angle = 2 * pi * i / 46 + rng.uniform(-0.07, 0.07)
                away, shade = rng.uniform(0.125, 0.165), rng.uniform(0.75, 1.15)
                side = Vec3(cos(angle), 0, sin(angle))
                points = [
                    side * (away + rng.uniform(0.0, 0.06)) + Vec3(0, low - rng.uniform(0.03, 0.10), 0),
                    side * away * 0.92 + Vec3(0, low + 0.14, 0),
                    side * (away + rng.uniform(-0.01, 0.03)) + Vec3(0, low + rng.uniform(0.31, 0.38), 0),
                ]
                add_stick(wood, points, [0.010, 0.014, 0.005], (0.92 * shade, 0.76 * shade, 0.42 * shade), 4)
        for height in ROPES:
            for turn in range(2):
                y = height + turn * 0.032
                rope = [Vec3(cos(2 * pi * i / 16) * 0.165, y, sin(2 * pi * i / 16) * 0.165) for i in range(17)]
                add_stick(wood, rope, [0.016] * 17, (0.42, 0.32, 0.20), 6)
        self.body = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True)
        self.body.set_shader_input("grain_size", 0.35)
        self.way = Vec3(0, 0, 1)
        self.strength = 0.0
        self.seconds = 99.0  # since the last blow

    def take_blow(self, way: tuple[float, float], strength: float) -> None:
        """way: of the blow on the map. strength: 1 = the strongest."""
        self.way = Vec3(way[0], 0, -way[1]).normalized()
        self.strength, self.seconds = strength, 0.0
        Flying(STRAW, self.position + Vec3(0, 1.0, 0))
        sounds.play("hay", self.position, loudness=1.3, pitch=0.8)
        sounds.play("hit", self.position, loudness=0.55, pitch=0.7)

    def update(self) -> None:
        """It leans away from the blow and swings until it is still again."""
        if self.seconds > 2:
            return
        self.seconds += time.dt
        lean = SWING * self.strength * exp(-CALMS * self.seconds) * sin(SWING_SPEED * self.seconds)
        self.body.rotation = (lean * self.way.z, 0, -lean * self.way.x) if self.seconds < 2 else (0, 0, 0)

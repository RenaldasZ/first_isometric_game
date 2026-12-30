"""The load of dry wood that Polyphemus throws into his cave. It flies in as one bundle and falls apart on the ground."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, clamp

from client.world.cleanup import set_enabled
from client.world.meshes import MeshBuilder
from client.world.pieces import add_stick
from client.world.shaders import wood_shader
from client.world.shapes import lathe
from shared.cave import OPENING_Y
from shared.homecoming import FALLS_IN, FIREWOOD

LENGTH, THICK = 1.9, 0.15  # tiles: of a log, and from its middle to its bark
LAYERS = (5, 4, 2, 1)  # logs in the heap, from the ground up
APART = 2.15 * THICK
COMES_FROM = Vec3(2.5, 1.9, -OPENING_Y - 1.3)  # in the dark behind the opening
RISES = 0.8  # tiles, in the middle of the flight
SCATTERS_IN = 0.6  # seconds
HOPS = 0.35  # tiles
LIES_TURNED = 118  # degrees
TURNS_IN_AIR = 75


class Firewood(Entity):
    def __init__(self, parent: Entity) -> None:
        super().__init__(parent=parent, enabled=False)
        x, y, width, height = FIREWOOD
        self.place = Vec3(x + width / 2, 0, -(y + height / 2))
        rng = random.Random(43)
        models = [_make_log(rng) for _ in range(4)]
        self.logs, self.tied, self.lying = [], [], []
        for i in range(sum(LAYERS)):
            log = Entity(parent=self, model=models[i % len(models)], shader=wood_shader, double_sided=True)
            log.set_shader_input("grain_size", 0.4)
            self.logs.append(log)
        for i in range(sum(LAYERS)):  # tied together, seen from the end: three in the middle, the others around
            count, radius = (3, 0.18) if i < 3 else (9, 0.47)
            angle = 2 * pi * i / count
            self.tied.append((Vec3(cos(angle) * radius, 0.62 + sin(angle) * radius, rng.uniform(-0.12, 0.12)), 0.0))
        for layer, count in enumerate(LAYERS):
            for i in range(count):
                aside = (i - (count - 1) / 2) * APART + rng.uniform(-0.03, 0.03)
                self.lying.append((
                    Vec3(aside, THICK + layer * APART * 0.86, rng.uniform(-0.14, 0.14)), rng.uniform(-5, 5) * (1 + layer),
                ))
        self.ropes = [
            Entity(parent=self, model=lathe([(0.63, -0.03), (0.66, 0), (0.63, 0.03)], 20), shader=wood_shader, double_sided=True,
                   position=(0, 0.62, along), rotation_x=90)
            for along in (-0.5, 0.5)
        ]
        for rope in self.ropes:
            rope.set_shader_input("grain_size", 0.1)
            rope.model.colors = [(0.50, 0.40, 0.25, 1)] * len(rope.model.vertices)
            rope.model.generate()

    def show(self, seconds: float | None) -> None:
        """seconds: how long ago it was thrown. None = not yet."""
        set_enabled(self, seconds is not None)
        if seconds is None:
            return
        flown = clamp(seconds / FALLS_IN, 0, 1)
        self.position = COMES_FROM + (self.place - COMES_FROM) * flown + Vec3(0, RISES * 4 * flown * (1 - flown), 0)
        self.rotation = (-25 * (1 - flown), LIES_TURNED + TURNS_IN_AIR * (1 - flown), 0)
        scattered = clamp((seconds - FALLS_IN) / SCATTERS_IN, 0, 1)
        for rope in self.ropes:
            set_enabled(rope, not scattered)
        eased = 1 - (1 - scattered) ** 2
        for i, (log, (tied, _), (lies, turned)) in enumerate(zip(self.logs, self.tied, self.lying)):
            hop = HOPS * (0.4 + 0.6 * (i * 5 % 7) / 6) * sin(pi * scattered) * (1 - scattered)
            log.position = tied + (lies - tied) * eased + Vec3(0, hop, 0)
            log.rotation = (90, turned * eased, 0)


def _make_log(rng: random.Random):
    """Standing, because the grain of the wood runs upward. A dry branch, a little bent, with a stump of a twig."""
    mesh, points = MeshBuilder(), []
    bend, thick = rng.uniform(-0.05, 0.05), THICK * rng.uniform(0.78, 1.0)
    for i in range(8):
        up = i / 7
        points.append(Vec3(bend * sin(pi * up), (up - 0.5) * LENGTH * rng.uniform(0.98, 1.0), 0.02 * sin(up * 9)))
    shade = rng.uniform(0.85, 1.1)
    tint = (0.56 * shade, 0.46 * shade, 0.36 * shade)
    add_stick(mesh, points, [thick * rng.uniform(0.92, 1.04) * (1 - 0.18 * i / 7) for i in range(8)], tint, 14)
    knot = points[rng.randint(3, 5)]
    angle = rng.uniform(0, 2 * pi)
    out = Vec3(cos(angle), 0.8, sin(angle))
    add_stick(mesh, [knot, knot + out * (thick + 0.07)], [0.05, 0.035], tint, 8)
    return mesh.build()

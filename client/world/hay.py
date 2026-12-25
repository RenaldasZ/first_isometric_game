import random
from math import cos, pi, sin, sqrt

from ursina import Entity, Vec3, clamp, color, time

from client.world.meshes import MeshBuilder
from client.world.plants import add_leaves, leaf_entity
from client.world.shapes import lathe, to_3d
from shared.quests import STROKES_PER_PILE
from shared.world import HAY_TILES

STRAW = (0.86, 0.70, 0.36)
STRAW_SIZE = {"length": (0.05, 0.11), "width": (0.004, 0.007)}
LOOSE_RADIUS = 0.95
STACK_RADIUS, STACK_HEIGHT = 0.46, 0.72
PULL_START, PULL_TIME = 0.35, 0.5  # seconds: when during a stroke the hay moves, and how long


class HayPile(Entity):
    """Hay in one place. It lies loose at first; raking turns it into a neat stack."""

    def __init__(self, tile: tuple[int, int], loose: MeshBuilder, stack: MeshBuilder, turn: float) -> None:
        super().__init__(position=to_3d(*tile), rotation_y=turn)
        self.loose = leaf_entity(self, loose)
        self.stack = leaf_entity(self, stack)
        self.strokes = 0.0  # as drawn: moves smoothly toward the real number
        self.waited = 0.0  # since the stroke started
        self._show()

    def refresh(self, strokes: int) -> None:
        if self.strokes == strokes:
            self.waited = 0.0
            return
        self.waited += time.dt
        if self.waited > PULL_START:
            change = time.dt / PULL_TIME
            self.strokes += clamp(strokes - self.strokes, -change, change)
            self._show()

    def _show(self) -> None:
        done = self.strokes / STROKES_PER_PILE
        self.loose.enabled = done < 1
        self.loose.scale = Vec3(1 - 0.6 * done, 1 + 0.5 * done, 1 - 0.6 * done)
        self.stack.enabled = done > 0
        self.stack.scale = Vec3(0.5 + 0.5 * done, max(done, 0.01), 0.5 + 0.5 * done)


def make_hay() -> list[HayPile]:
    rng = random.Random(31)  # the same hay for every player
    loose, stack = _loose_hay(rng), _haystack(rng)
    return [HayPile(tile, loose, stack, rng.uniform(0, 360)) for tile in HAY_TILES]


def _loose_hay(rng: random.Random) -> MeshBuilder:
    mesh = MeshBuilder()
    spots = []
    for _ in range(1400):
        angle = rng.uniform(0, 2 * pi)
        edge = LOOSE_RADIUS * (0.90 + 0.10 * sin(angle * 5))
        away = sqrt(rng.random()) * edge
        height = 0.03 + rng.random() * 0.17 * (1 - (away / LOOSE_RADIUS) ** 2)
        spots.append(Vec3(cos(angle) * away, height, sin(angle) * away))
    # Lit from far below, so all straws look up like the ground under them.
    add_leaves(mesh, rng, spots, Vec3(0, -3, 0), STRAW, rise=0, sway=0, **STRAW_SIZE)
    return mesh


def _haystack(rng: random.Random) -> MeshBuilder:
    """A round heap with a pointed top: a solid core covered with straws."""
    outline = [
        (STACK_RADIUS * share, STACK_HEIGHT * height)
        for share, height in ((0.95, 0), (1.0, 0.15), (0.92, 0.40), (0.68, 0.70), (0.30, 0.93), (0, 1.0))
    ]
    mesh = MeshBuilder()
    core = lathe([(radius * 0.94, height * 0.96) for radius, height in outline], 20)
    dark = color.rgba(*(part * 0.62 for part in STRAW), 0)
    mesh.add(list(core.vertices), list(core.normals), [dark] * len(core.vertices), list(core.triangles))

    spots = []
    for _ in range(2800):
        height = 1 - rng.random() ** 0.7  # more of them lower, where the heap is wider
        part = height * STACK_HEIGHT
        for (r1, h1), (r2, h2) in zip(outline, outline[1:]):
            if h1 <= part <= h2:
                radius = r1 + (r2 - r1) * (part - h1) / (h2 - h1)
                break
        angle = rng.uniform(0, 2 * pi)
        spots.append(Vec3(cos(angle) * radius, part + 0.01, sin(angle) * radius) * 1.02)
    add_leaves(mesh, rng, spots, Vec3(0, STACK_HEIGHT * 0.25, 0), STRAW, rise=-0.8, sway=0, **STRAW_SIZE)
    return mesh

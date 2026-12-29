"""Feathers of Icarus on the path, and the leaves that fall from the tree after him."""
import random
from math import cos, pi, sin

from ursina import Entity, Vec3, color, destroy, time

from client.world.forest_ground import forest_height
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder
from client.world.plants import leaf_entity
from client.world.shapes import to_3d
from shared.forest import ICARUS_TILE, PATHS
from shared.world import Tile

WHITE, GREY = (0.90, 0.88, 0.82), (0.34, 0.32, 0.31)
# Along a feather: how far from its root, how wide it is, and its color.
SHAPE = ((0.0, 0.004, WHITE), (0.22, 0.008, WHITE), (0.30, 0.034, WHITE), (0.68, 0.042, WHITE), (0.88, 0.030, GREY), (1.0, 0.002, GREY))
TRIANGLES = [i + corner for i in range(0, 2 * len(SHAPE) - 2, 2) for corner in (0, 1, 2, 1, 3, 2)]
ON_PATH, AROUND_HIM = 24, 9  # how many
LEAVES, LEAVES_FALL_FROM = 46, (2.2, 4.6)  # how many, and how high (tiles)
LEAF_SPEED = (0.8, 1.5)  # tiles per second
GREENS = ((0.36, 0.49, 0.19), (0.43, 0.53, 0.20), (0.50, 0.46, 0.18))


STANDING_FEATHER = Vec3(-0.25, 1, -0.15).normalized()  # where a feather that sticks out of the ground points
CRANE_FEATHER = 0.44  # tiles


def make_feather(parent: Entity) -> Entity:
    """A long one of a crane, from its place in the hand to its end. It points up."""
    mesh = MeshBuilder()
    for turn in (0, 1):  # two crossed planes, so it is seen from every side
        side = Vec3(1 - turn, 0, turn)
        vertices, colors = [], []
        for part, wide, tint in SHAPE:
            for way in (-1, 1):
                vertices.append(Vec3(0, (part - 0.16) * CRANE_FEATHER, 0.05 * part * part) + side * way * wide * (1.3 if turn == 0 else 0.45))
                colors.append(color.rgba(*tint, 0))
        mesh.add(vertices, [Vec3(0, 1, 0)] * len(vertices), colors, TRIANGLES)
    return leaf_entity(parent, mesh)


def _add_feather(mesh: MeshBuilder, rng: random.Random, place: Vec3) -> None:
    angle, length = rng.uniform(0, 2 * pi), rng.uniform(0.24, 0.38)
    ahead, side = Vec3(cos(angle), 0, sin(angle)), Vec3(-sin(angle), 0, cos(angle))
    tilt, bend = rng.uniform(-0.25, 0.25), rng.uniform(-0.12, 0.12)
    vertices, colors = [], []
    for part, wide, tint in SHAPE:
        middle = place + ahead * length * part + side * bend * part * part + Vec3(0, 0.03 + 0.10 * part * part * length, 0)
        for way in (-1, 1):
            vertices.append(middle + side * way * wide + Vec3(0, way * wide * tilt, 0))
            colors.append(color.rgba(*tint, 0))
    mesh.add(vertices, [Vec3(0, 1, 0)] * len(vertices), colors, TRIANGLES)


class PathFeathers(Entity):
    """They lie on the third path, and there are more of them nearer to Icarus."""

    def __init__(self) -> None:
        super().__init__()
        rng, mesh = random.Random(3), MeshBuilder()
        _, start, bend, _ = PATHS[2]
        end = ICARUS_TILE[0] - 0.5, ICARUS_TILE[1] + 1.8
        spots = []
        for i in range(ON_PATH):
            part = 2 * (i / ON_PATH) ** 0.7
            (x1, y1), (x2, y2) = (start, bend) if part < 1 else (bend, end)
            spots.append((x1 + (x2 - x1) * (part % 1), y1 + (y2 - y1) * (part % 1), 0.45))
        spots += [(ICARUS_TILE[0] + 0.5, ICARUS_TILE[1] + 0.5, 0.95)] * AROUND_HIM
        for x, y, spread in spots:
            x, y = x + rng.gauss(0, spread), y + rng.gauss(0, spread)
            _add_feather(mesh, rng, Vec3(x, forest_height(x, -y), -y))
        leaf_entity(self, mesh).hide(SUN_VIEW)


class FallingLeaves(Entity):
    """They come down slowly, swing from side to side, and disappear on the ground."""

    def __init__(self, tile: Tile) -> None:
        super().__init__(position=to_3d(*tile))
        rng = random.Random()
        self.leaves = []
        for _ in range(LEAVES):
            mesh, tint = MeshBuilder(), color.rgba(*rng.choice(GREENS), 0)
            long, wide = rng.uniform(0.07, 0.11), rng.uniform(0.03, 0.05)
            corners = [Vec3(-long, 0, 0), Vec3(0, 0, wide), Vec3(long, 0, 0), Vec3(0, 0, -wide)]
            mesh.add(corners, [Vec3(0, 1, 0)] * 4, [tint] * 4, [0, 1, 2, 0, 2, 3])
            leaf = leaf_entity(self, mesh)
            leaf.start = Vec3(rng.gauss(0, 0.75), rng.uniform(*LEAVES_FALL_FROM), rng.gauss(0, 0.75))
            leaf.speed, leaf.phase = rng.uniform(*LEAF_SPEED), rng.uniform(0, 2 * pi)
            self.leaves.append(leaf)
        self.age = 0.0
        self.update()

    def update(self) -> None:
        self.age += time.dt
        for leaf in self.leaves:
            swing = leaf.phase + self.age * 3.2
            leaf.position = leaf.start + Vec3(sin(swing) * 0.22, -self.age * leaf.speed, cos(swing * 0.8) * 0.18)
            leaf.rotation = (cos(swing) * 40, leaf.phase * 57 + self.age * 60, sin(swing) * 35)
            leaf.visible = leaf.y > 0.02
        if self.age * LEAF_SPEED[0] > LEAVES_FALL_FROM[1]:
            destroy(self)

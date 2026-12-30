"""The shore of Crete in the evening, the hill and the trees on it. The palace on its top is in palace.py."""
import random

from panda3d.core import NodePath
from ursina import Entity, Vec3, color

from client.world.boat import Boat
from client.world.crete_ground import crete_earth, crete_grass, crete_height
from client.world.forest_trees import Tree, make_olive
from client.world.grass import Grass
from client.world.light import SUN_VIEW
from client.world.meshes import MeshBuilder, surface_mesh
from client.world.minoan import add_horns, add_paving
from client.world.palace import Palace
from client.world.pieces import add_rock
from client.world.plants import add_cypresses, add_leaves, leaf_entity, random_vector
from client.world.sea import CALM, HORIZON, add_water, show_tide
from client.world.shaders import stone_shader, terrain_shader
from client.world.terrain import WATER_LEVEL
from shared.crete import (
    CRETE_BOAT, CYPRESSES, HILL, HILL_FOOT, HILL_TOP, HORNS, OLIVES, PALACE_FROM, PALACE_FRONT, PALACE_TO, ROAD_ENDS, ROAD_HALF_WIDTH, ROAD_X, ROCKS, SHORE,
    distance_to_road, hill_height,
)
from shared.world import GRID_HEIGHT, GRID_WIDTH

MARGIN, NEAR = 26, 6  # tiles of land around the map, and how far from it the points of the ground are close to each other
DETAIL = 0.5
OLIVE_KINDS = 3
OUTER_OLIVES = 26
BUSHES = 95
LIMESTONE = (0.90, 0.85, 0.74)


class Crete(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(51)  # the same for every player
        self._olives: list[Tree] = []
        self.palace = Palace(self)
        self._steps = [
            self._add_ground, self._add_water, self._add_grass, *[self._make_olive] * OLIVE_KINDS, self._add_trees,
            self._add_bushes, self._add_stones, self._add_yard, *self.palace.steps,
        ]
        self.boat = Boat(CRETE_BOAT, turn=14, parent=self)
        self.boat.y = crete_height(self.boat.x, self.boat.z) + 0.02
        self.boat.show_sail(True)

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Let the player be seen through leaves and columns. place: the middle of the player."""
        self.setShaderInput("watched", place)

    def _on_ground(self, x: float, y: float) -> Vec3:
        return Vec3(x, crete_height(x, -y), -y)

    @staticmethod
    def _points() -> tuple[list[float], list[float]]:
        def axis(length: int) -> list[float]:
            near = [i * DETAIL for i in range(int(-NEAR / DETAIL), int((length + NEAR) / DETAIL) + 1)]
            return [*range(-MARGIN, -NEAR, 2), *near, *range(length + NEAR + 2, length + MARGIN + 1, 2)]

        return axis(GRID_WIDTH), [-y for y in axis(GRID_HEIGHT)]

    def _add_ground(self) -> None:
        def point(x: float, z: float):
            height, e = crete_height(x, z), DETAIL
            normal = Vec3(
                crete_height(x - e, z) - crete_height(x + e, z), 2 * e, crete_height(x, z - e) - crete_height(x, z + e),
            ).normalized()
            wet = min(max((WATER_LEVEL + 0.16 - height) / 0.14, 0), 1)
            return height, normal, color.rgba(crete_grass(x, z), wet, crete_earth(x, z), 1)

        Entity(parent=self, shader=terrain_shader, model=surface_mesh(*self._points(), point)).hide(SUN_VIEW)

    def _add_water(self) -> None:
        xs, zs = self._points()
        xs, zs = [-HORIZON, *xs, GRID_WIDTH + HORIZON], [*zs, -GRID_HEIGHT - HORIZON]
        water = add_water(self, xs, zs, crete_height, lambda x, z: (-z - SHORE) / 12 - 0.55)
        show_tide(water, CALM)

    def _add_grass(self) -> None:
        Grass(self, crete_grass, margin=5, detail=2, hill=(HILL_FOOT, HILL_TOP, HILL))

    # --- What grows there ---

    def _make_olive(self) -> None:
        self._olives.append(make_olive(self.random))
        self._olives[-1].shape.detachNode()  # only its copies are drawn

    def _add_trees(self) -> None:
        rng = self.random
        places = [(x + 0.5, y + 0.5, rng.uniform(0.95, 1.2)) for x, y in OLIVES]
        while len(places) < len(OLIVES) + OUTER_OLIVES:
            x, y = rng.uniform(-18, GRID_WIDTH + 18), rng.uniform(-8, SHORE - 5)
            if not -1.5 < x < GRID_WIDTH + 1.5 and all(abs(x - a) + abs(y - b) > 3.5 for a, b, _ in places):
                places.append((x, y, rng.uniform(0.9, 1.3)))
        for i, (x, y, size) in enumerate(places):
            tree: NodePath = self.attachNewNode("olive")
            tree.setPos(self._on_ground(x, y))
            tree.setH(rng.uniform(0, 360))
            tree.setScale(size)
            self._olives[i % OLIVE_KINDS].shape.instanceTo(tree)
        cypresses = [(x + 0.5, y + 0.5) for x, y in CYPRESSES]
        cypresses += [(x, rng.uniform(1.0, 2.2)) for x in (1.5, 4.5, 36.0, 39.0)]
        add_cypresses(self, rng, [(self._on_ground(x, y), rng.uniform(0.9, 1.25)) for x, y in cypresses])

    def _add_bushes(self) -> None:
        """Thyme and other dry bushes, low enough to walk through."""
        rng, mesh, planted = self.random, MeshBuilder(), 0
        while planted < BUSHES:
            x, y = rng.uniform(-8, GRID_WIDTH + 8), rng.uniform(HILL_TOP, SHORE - 1.5)
            if distance_to_road(x, y) < ROAD_HALF_WIDTH + 0.7:
                continue
            planted += 1
            size, center = rng.uniform(0.13, 0.30), self._on_ground(x, y)
            spots = []
            for _ in range(int(750 * size)):
                way = random_vector(rng).normalized()
                spots.append(center + Vec3(way.x, abs(way.y) * 0.8, way.z) * size * rng.uniform(0.45, 1.0))
            tint = rng.choice([(0.50, 0.55, 0.36), (0.58, 0.54, 0.36), (0.55, 0.42, 0.55)])
            add_leaves(mesh, rng, spots, center, tint, rise=0.8, sway=0.2)
        leaf_entity(self, mesh)

    # --- Stones ---

    def _add_stones(self) -> None:
        rng, rocks = self.random, MeshBuilder()
        for x, y in ROCKS:
            for size, away in ((rng.uniform(0.42, 0.55), 0.0), (0.24, 0.45), (0.15, 0.6)):
                spot = self._on_ground(x + 0.5 + rng.uniform(-away, away), y + 0.5 + rng.uniform(-away, away))
                add_rock(rocks, rng, spot + Vec3(0, size * 0.3, 0), size, 14)
        for _ in range(170):
            x, y = rng.uniform(-6, GRID_WIDTH + 6), rng.uniform(HILL_TOP, SHORE + 3)
            if distance_to_road(x, y) > ROAD_HALF_WIDTH + 0.3:
                size = 0.04 + 0.13 * rng.random() ** 3
                add_rock(rocks, rng, self._on_ground(x, y) + Vec3(0, size * 0.2, 0), size, 9)
        Entity(parent=self, model=rocks.build(), shader=stone_shader, double_sided=True)

    def _add_yard(self) -> None:
        """The road from the beach, the paved yard and the horns that are seen from the sea."""
        rng, paving, horns = self.random, MeshBuilder(), MeshBuilder()
        add_paving(paving, rng, (ROAD_X - ROAD_HALF_WIDTH, HILL_TOP, 2 * ROAD_HALF_WIDTH, ROAD_ENDS - HILL_TOP), hill_height, LIMESTONE, size=(1.1, 0.75))
        add_paving(paving, rng, (PALACE_FROM, PALACE_FRONT - 2, PALACE_TO - PALACE_FROM, HILL_TOP - PALACE_FRONT + 2), hill_height, LIMESTONE)
        Entity(parent=self, model=paving.build(), shader=stone_shader, double_sided=True).hide(SUN_VIEW)
        x, y, width, depth = HORNS
        middle = Vec3(x + width / 2, hill_height(y), -(y + depth / 2))
        add_horns(horns, middle + Vec3(0, 0.45, 0), width * 0.78, 2.5, 0.55, Vec3(1, 0, 0))
        self.palace.add_step(horns, middle, Vec3(width * 0.92, 0.45, depth * 0.95))
        Entity(parent=self, model=horns.build(), shader=stone_shader, double_sided=True)

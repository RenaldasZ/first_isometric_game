"""The forest on the other side of the sea, where the second chapter begins."""
import random
from math import cos, hypot, pi, sin

from panda3d.core import ColorBlendAttrib, NodePath
from ursina import Entity, Mesh, Vec3, camera, color

from client.world.boat import Boat
from client.world.forest_ground import forest_earth, forest_grass, forest_height
from client.world.forest_trees import Tree, add_shadow, make_hollow_oak, make_oak, make_pine
from client.world.grass import Grass
from client.world.light import FOREST_SUN, PLAYER_VIEW, SUN_VIEW
from client.world.meadow import DoorStone, add_meadow_flowers, add_rock_with_cave, rock_top
from client.world.meshes import MeshBuilder, surface_mesh
from client.world.pieces import add_box, add_rock, add_stick
from client.world.plants import leaf_entity
from client.world.sea import CALM, add_water, show_tide
from client.world.shaders import light_shaft_shader, plain_shader, stone_shader, terrain_shader, wood_shader
from client.world.shapes import to_3d
from client.world.terrain import WATER_LEVEL, distance_outside_map
from client.world.undergrowth import add_dry_leaves, add_mossy_rock, add_mushroom, make_fern
from shared.forest import (
    BEE_TREE, BOULDERS, BRIDGE, CLEARING, CLEARING_SIZE, FALLEN_TREE, FOREST_BOAT, FOREST_TREES, MEADOW, MEADOW_SIZE, SHORE, STREAM,
    distance_to_paths, distance_to_stream, is_for_trees, rock_foot,
)
from shared.world import GRID_HEIGHT, WIDEST

MARGIN = 24  # tiles of land that are seen around the map
DETAIL, NEAR = 0.5, 6  # tiles between the points of the ground, and how far outside the map they are so close
GRASS_MARGIN = 10
OAKS, PINES = 4, 3  # different ones; all trees are their copies
OUTER_TREES = 205
ROCK_TREES = ((44.6, 0.42), (46.4, 0.22), (51.2, 0.36), (53.6, 0.16), (56.5, 0.40), (59.5, 0.2))  # x, and how far behind the edge; pines on the rock
SHADOWS_FROM = 12  # tiles outside the map
REGION = 12  # tiles; what grows in the same region is left out of the picture together when nothing of it is seen
FERNS, LEAVES = 270, 6800
SHAFTS = 16
SHAFT_LENGTH = 9.0


def _axis(length: int) -> list[float]:
    """Where the ground has points. They are farther from each other where players do not come near."""
    near = range(int(-NEAR / DETAIL), int((length + NEAR) / DETAIL) + 1)
    return [*range(-MARGIN, -NEAR), *(i * DETAIL for i in near), *range(length + NEAR + 1, length + MARGIN + 1)]


def _points() -> tuple[list[float], list[float]]:
    return _axis(WIDEST), [-y for y in _axis(GRID_HEIGHT)]


class Forest(Entity):
    """Everything that is seen there, except for people. Nothing here ever moves by itself but leaves and water.

    It takes some seconds to make, so it is empty at first. Call grow() until is_grown; between the calls the game can
    draw a frame, and the window does not freeze.
    """

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(31)  # the same forest for every player
        self._heights: dict[tuple[float, float], float] = {}
        self._regions: dict[tuple[int, int], NodePath] = {}
        self._oaks: list[Tree] = []
        self._pines: list[Tree] = []
        self._steps = [
            self._add_ground, self._add_water, self._add_grass,
            *[self._make_oak] * OAKS, *[self._make_pine] * PINES, self._add_trees, self._add_bee_tree,
            self._add_undergrowth, self._add_stones, self._add_bridge, self._add_fallen_tree, self._add_light_shafts,
            lambda: add_rock_with_cave(self), lambda: add_meadow_flowers(self), self._add_door_stone,
        ]
        self.boat = Boat(FOREST_BOAT, turn=128, parent=self)

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Let the player be seen through the leaves. place: the middle of the player."""
        self.setShaderInput("watched", place)

    # --- The land ---

    def _height(self, x: float, z: float) -> float:
        """Remembers what is already calculated: every point of the ground is needed many times."""
        if (x, z) not in self._heights:
            self._heights[x, z] = forest_height(x, z)
        return self._heights[x, z]

    def _add_ground(self) -> None:
        def point(x: float, z: float):
            height, e = self._height(x, z), DETAIL
            normal = Vec3(
                self._height(x - e, z) - self._height(x + e, z), 2 * e,
                self._height(x, z - e) - self._height(x, z + e),
            ).normalized()
            wet = min(max((WATER_LEVEL + 0.16 - height) / 0.14, 0), 1)
            return height, normal, color.rgba(forest_grass(x, z), wet, forest_earth(x, z), 1)

        ground = Entity(parent=self, shader=terrain_shader, model=surface_mesh(*_points(), point))
        ground.hide(SUN_VIEW)  # shadows fall on it, but it has none of its own

    def _add_water(self) -> None:
        water = add_water(self, *_points(), self._height, lambda x, z: (SHORE - x + z) / 12 - 0.6, is_fresh=True)
        show_tide(water, CALM)

    def _add_grass(self) -> None:
        Grass(self, forest_grass, GRASS_MARGIN, detail=2, map_width=WIDEST)

    def _on_ground(self, x: float, y: float) -> Vec3:
        return Vec3(x, forest_height(x, -y), -y)

    def _add_place(self, name: str, x: float, y: float) -> NodePath:
        """Where a copy of a tree or of a fern will stand. The computer checks a few regions much faster than all of the copies."""
        region = int(x // REGION), int(y // REGION)
        if region not in self._regions:
            self._regions[region] = self.attachNewNode("region")
        return self._regions[region].attachNewNode(name)

    # --- Trees ---

    def _make_oak(self) -> None:
        self._oaks.append(make_oak(self.random))
        self._oaks[-1].shape.detachNode()  # only its copies are drawn

    def _make_pine(self) -> None:
        self._pines.append(make_pine(self.random))
        self._pines[-1].shape.detachNode()

    def _add_trees(self) -> None:
        rng, oaks, pines = self.random, self._oaks, self._pines
        shadows = MeshBuilder()
        places = [(x + 0.5, y + 0.5) for x, y in FOREST_TREES] + self._outer_places()
        for x, y in places:
            tree, size = rng.choice(oaks if rng.random() < 0.55 else pines), rng.uniform(0.85, 1.18)
            place = self._add_place("tree", x, y)
            place.setPos(self._on_ground(x, y))
            place.setH(rng.uniform(0, 360))
            place.setScale(size)
            place.hide(SUN_VIEW)
            tree.shape.instanceTo(place)
            if distance_outside_map(x, -y, WIDEST) < SHADOWS_FROM:
                add_shadow(shadows, rng, tree, self._on_ground(x, y), size)
        for x, part in ROCK_TREES:
            tree, size = rng.choice(pines), rng.uniform(0.6, 0.85)
            place = self._add_place("tree", x, rock_foot(min(x, 59)))
            place.setPos(rock_top(x, part) - Vec3(0, 0.15, 0))
            place.setH(rng.uniform(0, 360))
            place.setScale(size)
            place.hide(SUN_VIEW)
            tree.shape.instanceTo(place)
            add_shadow(shadows, rng, tree, rock_top(x, part), size)
        seen_by_sun = Entity(parent=self, model=shadows.build(), shader=plain_shader, double_sided=True)
        seen_by_sun.set_shader_input("shine", 0.0)
        seen_by_sun.hide(PLAYER_VIEW)

    def _add_bee_tree(self) -> None:
        rng, place = random.Random(6), self._on_ground(BEE_TREE[0] + 0.5, BEE_TREE[1] + 0.5)
        tree, shadow = make_hollow_oak(rng), MeshBuilder()
        tree.shape.parent = self
        tree.shape.position = place
        tree.shape.hide(SUN_VIEW)
        add_shadow(shadow, rng, tree, place, 1.0)
        seen_by_sun = Entity(parent=self, model=shadow.build(), shader=plain_shader, double_sided=True)
        seen_by_sun.set_shader_input("shine", 0.0)
        seen_by_sun.hide(PLAYER_VIEW)

    def _outer_places(self) -> list[tuple[float, float]]:
        """Around the map. Near the lower corner of the screen there are fewer, because they would hide the map."""
        rng, places = self.random, []
        for _ in range(9000):
            x, y = rng.uniform(-MARGIN, WIDEST + MARGIN), rng.uniform(-MARGIN, GRID_HEIGHT + MARGIN)
            away = distance_outside_map(x, -y, WIDEST)
            apart = 2.3 if min(x, y) < 0 else 3.2
            if away < 0.8 or not is_for_trees(x, y):
                continue
            if all(hypot(x - a, y - b) > apart for a, b in places):
                places.append((x, y))
            if len(places) == OUTER_TREES:
                break
        return places

    # --- Under the trees ---

    def _add_undergrowth(self) -> None:
        rng = self.random
        ferns = [make_fern(self, rng) for _ in range(4)]
        planted = 0
        while planted < FERNS:
            x, y = rng.uniform(-4, WIDEST + 4), rng.uniform(-4, GRID_HEIGHT + 4)
            in_light = hypot(x - CLEARING[0], y - CLEARING[1]) < CLEARING_SIZE - 0.5
            in_light |= hypot(x - MEADOW[0], y - MEADOW[1]) < MEADOW_SIZE or y < rock_foot(x) + 0.3
            if x + y < 16 or in_light or distance_to_paths(x, y) < 1.4 or distance_to_stream(x, y) < 1.4:
                continue
            for _ in range(rng.randint(1, 4)):  # they grow in groups
                place = self._add_place("fern", x, y)
                place.setPos(self._on_ground(x + rng.gauss(0, 0.45), y + rng.gauss(0, 0.45)))
                place.setH(rng.uniform(0, 360))
                place.setScale(rng.uniform(0.6, 1.15))
                rng.choice(ferns).copyTo(place)
                planted += 1
        for fern in ferns:
            fern.detachNode()
        self._join_ferns()

        spots = []
        while len(spots) < LEAVES:
            x, y = rng.uniform(-6, WIDEST + 6), rng.uniform(-6, GRID_HEIGHT + 6)
            if x + y > 15 and distance_to_stream(x, y) > 1.2 and hypot(x - MEADOW[0], y - MEADOW[1]) > MEADOW_SIZE - 1 and y > rock_foot(x):
                spots.append(self._on_ground(x, y))
        add_dry_leaves(self, rng, spots)

    def _join_ferns(self) -> None:
        """To send 270 ferns to the graphics card one by one takes longer than to draw them, so make one shape of all in a region.

        The sun sees the whole map at once, so for it all of them are one shape.
        """
        for_sun = self.attachNewNode("shadows of ferns")
        for region in self._regions.values():
            joined = region.attachNewNode("ferns")
            for fern in region.findAllMatches("fern"):
                fern.reparentTo(joined)
            joined.flattenStrong()
            joined.copyTo(for_sun)
            joined.hide(SUN_VIEW)
        for_sun.flattenStrong()
        for_sun.hide(PLAYER_VIEW)

    def _add_stones(self) -> None:
        rng = self.random
        rocks = MeshBuilder()
        for x, y in BOULDERS:
            add_mossy_rock(rocks, rng, Vec3(x + 0.5, 0.12, -y - 0.5), rng.uniform(0.55, 0.72))
            for _ in range(3):
                side = Vec3(rng.uniform(-0.6, 0.6), 0, rng.uniform(-0.6, 0.6))
                add_mossy_rock(rocks, rng, Vec3(x + 0.5, 0, -y - 0.5) + side, rng.uniform(0.12, 0.24), 9)
        for start, end in zip(STREAM, STREAM[1:]):  # in the water and on both banks
            for _ in range(int(hypot(end[0] - start[0], end[1] - start[1]) * 7)):
                part, aside = rng.random(), rng.gauss(0, 0.75)
                x = start[0] + (end[0] - start[0]) * part + aside * 0.6
                y = start[1] + (end[1] - start[1]) * part + aside * 0.8
                size = rng.uniform(0.05, 0.13) if rng.random() < 0.8 else rng.uniform(0.17, 0.30)
                if not BRIDGE[0] - 0.4 < x < BRIDGE[0] + BRIDGE[2] + 0.4 or not BRIDGE[1] - 0.4 < y < BRIDGE[1] + BRIDGE[3] + 0.4:
                    add_rock(rocks, rng, self._on_ground(x, y), size, 8)
        for _ in range(260):  # pebbles on the beach
            x, y = rng.uniform(-10, 18), rng.uniform(-10, 18)
            if 4 < x + y < 16:
                add_rock(rocks, rng, self._on_ground(x, y), 0.02 + 0.07 * rng.random() ** 2, 7)
        for x, y, size in ((1.6, 5.2, 0.55), (-1.5, 9.6, 0.8), (13.2, -3.0, 0.7), (3.4, 2.6, 0.35), (12.6, -5.2, 0.45)):
            add_rock(rocks, rng, self._on_ground(x, y), size, 14)  # and big ones by the sea
        Entity(parent=self, model=rocks.build(), shader=stone_shader)

    # --- What people and storms have left ---

    def _add_bridge(self) -> None:
        """Planks on two logs, with a rail on both sides."""
        rng = self.random
        x, y, length, width = BRIDGE
        wood = MeshBuilder()
        first, last = x + 0.7, x + length - 0.5
        for side in (0.35, width - 0.35):
            z = -y - side
            add_stick(wood, [Vec3(first - 0.2, -0.14, z), Vec3(last + 0.2, -0.14, z)], [0.10, 0.10], (0.50, 0.42, 0.34))
        along = first
        while along < last:
            wide = rng.uniform(0.17, 0.24)
            shade = rng.uniform(0.75, 1.05)
            middle = Vec3(along + wide / 2, -0.015 + rng.uniform(-0.01, 0.01), -y - width / 2 + rng.uniform(-0.05, 0.05))
            add_box(wood, middle, Vec3(wide - 0.025, 0.05, width + rng.uniform(-0.05, 0.12)), (0.64 * shade, 0.55 * shade, 0.44 * shade))
            along += wide
        for side in (-0.02, width + 0.02):
            z = -y - side
            posts = [first + 0.15, (first + last) / 2, last - 0.15]
            for post in posts:
                add_stick(wood, [Vec3(post, -0.5, z), Vec3(post + rng.uniform(-0.03, 0.03), 0.62, z)], [0.055, 0.045], (0.56, 0.47, 0.38))
            for height in (0.32, 0.57):
                add_stick(
                    wood, [Vec3(posts[0] - 0.25, height, z), Vec3(posts[1], height - 0.03, z), Vec3(posts[2] + 0.25, height + 0.01, z)],
                    [0.032, 0.035, 0.03], (0.60, 0.51, 0.41), 7,
                )
        bridge = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True)
        bridge.set_shader_input("grain_size", 0.8)

    def _add_fallen_tree(self) -> None:
        """Built standing and then laid down, because the grain of the wood runs upward."""
        rng = self.random
        x, y, _, length = FALLEN_TREE
        wood = MeshBuilder()
        points = [Vec3(0.05 * sin(i * 1.3), length * i / 8, 0.04 * cos(i)) for i in range(9)]
        add_stick(wood, points, [0.40 - 0.018 * i for i in range(9)], (0.50, 0.46, 0.36), 14)
        for part, angle, reach in ((0.35, 0.4, 0.8), (0.55, 2.4, 0.6), (0.72, 1.2, 0.9), (0.88, 3.0, 0.7)):
            start = Vec3(0, length * part, 0)
            end = start + Vec3(cos(angle) * reach, reach * 0.5, -sin(angle) * reach)
            add_stick(wood, [start, end], [0.10, 0.035], (0.46, 0.41, 0.33), 7)
        for i in range(9):  # roots torn out of the ground
            angle = 2 * pi * i / 9 + rng.uniform(-0.2, 0.2)
            tip = Vec3(cos(angle), 0, sin(angle)) * rng.uniform(0.55, 0.95) - Vec3(0, rng.uniform(0.05, 0.4), 0)
            add_stick(wood, [Vec3(cos(angle), 0.2, sin(angle)) * 0.2, tip], [0.12, 0.02], (0.42, 0.35, 0.28), 6)
        trunk = Entity(parent=self, model=wood.build(), shader=wood_shader, double_sided=True,
                       position=(x + 0.5, 0.30, -(y + length - 0.1)), rotation=(90, 0, 0))
        trunk.set_shader_input("grain_size", 0.9)

        mushrooms = MeshBuilder()
        spots = [(x + 0.5 + rng.uniform(0.35, 0.6) * rng.choice((-1, 1)), y + rng.uniform(0, length)) for _ in range(16)]
        for tree_x, tree_y in rng.sample(FOREST_TREES, 14):
            angle = rng.uniform(0, 2 * pi)
            spots += [(tree_x + 0.5 + cos(angle + i * 0.3) * 0.6, tree_y + 0.5 + sin(angle + i * 0.3) * 0.6) for i in range(4)]
        for spot_x, spot_y in spots:
            add_mushroom(mushrooms, self._on_ground(spot_x, spot_y), rng.uniform(0.8, 1.6), rng.choice(((0.62, 0.36, 0.20), (0.76, 0.58, 0.36))))
        leaf_entity(self, mushrooms)

    def _add_door_stone(self) -> None:
        self.door_stone = DoorStone(self)

    # --- Light ---

    def _add_light_shafts(self) -> None:
        """Every one is a flat stripe that faces the camera and leans toward the sun."""
        rng = self.random
        across = FOREST_SUN.cross(-camera.forward).normalized()
        vertices, uvs, triangles = [], [], []
        places = [(CLEARING[0] + rng.gauss(0, 3.2), CLEARING[1] + rng.gauss(0, 3.2)) for _ in range(SHAFTS // 2)]
        while len(places) < SHAFTS:
            x, y = rng.uniform(6, WIDEST), rng.uniform(6, GRID_HEIGHT)
            if x + y > 19 and distance_to_paths(x, y) < 2.5:
                places.append((x, y))
        for i, (x, y) in enumerate(places):
            low, high = to_3d(x - 0.5, y - 0.5), to_3d(x - 0.5, y - 0.5) + FOREST_SUN * SHAFT_LENGTH
            side = across * rng.uniform(0.35, 1.0)
            vertices += [low - side, low + side, high + side, high - side]
            uvs += [(-1, 0), (1, 0), (1, 1), (-1, 1)]
            triangles += [4 * i + corner for corner in (0, 1, 2, 0, 2, 3)]
        shafts = Entity(
            parent=self, model=Mesh(vertices=vertices, uvs=uvs, triangles=triangles), shader=light_shaft_shader, double_sided=True,
        )
        shafts.setAttrib(ColorBlendAttrib.make(
            ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne
        ))
        shafts.setDepthWrite(False)
        shafts.setBin("fixed", 5)
        shafts.hide(SUN_VIEW)

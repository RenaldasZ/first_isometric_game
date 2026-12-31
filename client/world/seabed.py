"""The bottom of the sea: sand with sea grass, rocks where corals grow, and light that falls from far above. The palace is in sea_palace.py."""
import random
from math import cos, hypot, pi, sin

from panda3d.core import NodePath, TransparencyAttrib
from ursina import Entity, Vec3, color

from client.world.bubbles import Bubbles
from client.world.corals import (
    FAN_COLORS, SPONGE_COLORS, add_red_coral, add_scallop, add_sea_fan, add_sea_grass, add_sponge, add_starfish, add_urchin,
)
from client.world.dolphins import Dolphins
from client.world.jars import add_jar, show_jars
from client.world.light import SEA_SUN, SUN_VIEW
from client.world.light_shafts import add_light_shafts
from client.world.meshes import MeshBuilder, surface_mesh
from client.world.pieces import add_rock
from client.world.plants import leaf_entity
from client.world.sea import HORIZON
from client.world.sea_palace import SeaPalace
from client.world.shaders import plain_shader, sea_leaf_shader, sea_shaft_shader, seabed_shader, stone_shader
from client.world.terrain import distance_outside_map, smooth_noise
from shared.seabed import AMPHORAE, MEADOWS, MIDDLE, REEFS, RISE_TILE, SEABED_BLOCKED, STEPS_FROM, is_on_reef
from shared.world import GRID_HEIGHT, GRID_WIDTH

MARGIN, NEAR = 30, 6  # tiles of sand around the map, and how far from it the points of the ground are close to each other
GRASS_KINDS, GRASS_PATCH, GRASS_RIBBONS = 3, 1.1, 520
FAN_KINDS, FANS = 6, 40
OUTER_REEFS = 26
SHAFTS, SHAFT_LENGTH = 30, 13.0
DUST = 900


class Seabed(Entity):
    """Like the forest, it is made in parts: call grow() until is_grown."""

    def __init__(self) -> None:
        super().__init__()
        self.random = random.Random(54)  # the same for every player
        self._grasses: list[NodePath] = []
        self._fans: list[NodePath] = []
        self._ledges: list[tuple[Vec3, Vec3]] = []  # places on the rocks where something can grow, and where they face
        self.palace = SeaPalace(self)
        self._steps = [
            self._add_ground, self._add_reefs, self._add_outer_reefs, *[self._make_grass] * GRASS_KINDS, self._plant_grass, self._add_red_corals,
            *[self._make_sea_fan] * FAN_KINDS, self._plant_sea_fans, self._add_sponges, self._add_small_things, self._add_amphorae, self._add_light, self._add_bubbles, *self.palace.steps, self._add_dolphins,
        ]

    @property
    def is_grown(self) -> bool:
        return not self._steps

    def grow(self) -> None:
        self._steps.pop(0)()

    def open_up(self, place: Vec3) -> None:
        """Let the player be seen through the columns. place: the middle of the player."""
        self.setShaderInput("watched", place)

    def _add_dolphins(self) -> None:
        self.dolphins = Dolphins(self)

    def _show(self, mesh: MeshBuilder, shine: float = 0.10) -> Entity:
        part = Entity(parent=self, model=mesh.build(), shader=plain_shader, double_sided=True)
        part.set_shader_input("shine", shine)
        return part

    def _add_ground(self) -> None:
        def axis(length: int) -> list[float]:
            return [-HORIZON, *range(-MARGIN, -NEAR, 2), *range(-NEAR, length + NEAR + 1), *range(length + NEAR + 2, length + MARGIN + 1, 2), length + HORIZON]

        def point(x: float, z: float):
            e = 0.5
            normal = Vec3(dune(x - e, z) - dune(x + e, z), 2 * e, dune(x, z - e) - dune(x, z + e)).normalized()
            under_grass = max(min((size + 0.8 - hypot(x - at_x, -z - at_y)) / 1.6, 1) for at_x, at_y, size in MEADOWS)
            return dune(x, z), normal, color.rgba(0, 0, 0.55 * max(under_grass, 0), 1)

        Entity(parent=self, shader=seabed_shader, model=surface_mesh(axis(GRID_WIDTH), [-y for y in axis(GRID_HEIGHT)], point)).hide(SUN_VIEW)

    # --- Rocks ---

    def _add_reefs(self) -> None:
        """Every one is a few rocks grown together."""
        rng, rocks = self.random, MeshBuilder()
        for x, y, size in REEFS:
            add_rock(rocks, rng, Vec3(x, size * 0.20, -y), size * 0.80, 22)
            turn = rng.uniform(0, 2 * pi)
            for i in range(6):
                angle, part = turn + i * pi / 3 + rng.uniform(-0.3, 0.3), size * rng.uniform(0.30, 0.52)
                away = size - part * 0.95
                add_rock(rocks, rng, Vec3(x + cos(angle) * away, part * 0.25, -y + sin(angle) * away), part, 15)
        self._find_ledges(rocks)
        cover_with_algae(rocks)
        for _ in range(150):
            x, y = rng.uniform(-6, GRID_WIDTH + 6), rng.uniform(STEPS_FROM + 1, GRID_HEIGHT + 6)
            if abs(x - MIDDLE) > 3.3:
                size = 0.04 + 0.13 * rng.random() ** 3
                add_rock(rocks, rng, Vec3(x, size * 0.2, -y), size, 9)
        Entity(parent=self, model=rocks.build(), shader=stone_shader, double_sided=True)

    def _find_ledges(self, rocks: MeshBuilder) -> None:
        for place, normal in zip(rocks.vertices, rocks.normals):
            if place.y > 0.12 and normal.y > 0.25 and normal.dot(Vec3(0.6, 0.6, -0.6)) > 0.35:
                self._ledges.append((place - normal * 0.03, normal))

    def _add_outer_reefs(self) -> None:
        """Big dark rocks around the map. On the near side they stay low, because they must not hide anything."""
        rng, rocks = self.random, MeshBuilder()
        for i in range(OUTER_REEFS):
            along = -8 + (GRID_WIDTH + 16) * (i // 2 + rng.random()) / (OUTER_REEFS / 2)
            away = rng.uniform(4, 11)
            x, y = (along, -away) if i % 2 else (-away, along)
            size = rng.uniform(1.8, 3.6)
            add_rock(rocks, rng, Vec3(x, size * 0.3 + dune(x, -y), -y), size, 16)
        for _ in range(16):
            along, away = rng.uniform(0, GRID_WIDTH), rng.uniform(3, 9)
            x, y = rng.choice(((along, GRID_HEIGHT + away), (GRID_WIDTH + away, along)))
            size = rng.uniform(0.5, 1.1)
            add_rock(rocks, rng, Vec3(x, size * 0.1, -y), size, 12)
        cover_with_algae(rocks)
        Entity(parent=self, model=rocks.build(), shader=stone_shader, double_sided=True)

    # --- What grows there ---

    def _make_grass(self) -> None:
        mesh = MeshBuilder()
        add_sea_grass(mesh, self.random, GRASS_PATCH, GRASS_RIBBONS)
        self._grasses.append(self._swaying(mesh))

    def _plant_grass(self) -> None:
        rng, meadow = self.random, self.attachNewNode("sea grass")
        meadow.hide(SUN_VIEW)
        for x, y, size in MEADOWS:
            for _ in range(int(size * size * 1.15)):
                angle, away = rng.uniform(0, 2 * pi), size * rng.random() ** 0.5 * 0.85
                patch = meadow.attachNewNode("patch")
                patch.setPos(x + cos(angle) * away, 0, -y + sin(angle) * away)
                patch.setH(rng.uniform(0, 360))
                patch.setScale(rng.uniform(0.85, 1.2))
                rng.choice(self._grasses).instanceTo(patch)

    def _pick_ledges(self, count: int) -> list[tuple[Vec3, Vec3]]:
        return self.random.sample(self._ledges, count)

    def _add_red_corals(self) -> None:
        corals = MeshBuilder()
        for place, normal in self._pick_ledges(64):
            add_red_coral(corals, self.random, place, self.random.uniform(0.38, 0.75), normal)
        self._show(corals, 0.16)

    def _make_sea_fan(self) -> None:
        mesh = MeshBuilder()
        add_sea_fan(mesh, self.random, Vec3(0, 0, 0), 1.0, FAN_COLORS[len(self._fans) % len(FAN_COLORS)])
        self._fans.append(self._swaying(mesh))

    def _plant_sea_fans(self) -> None:
        for i, (place, _) in enumerate(self._pick_ledges(FANS)):
            fan = self.attachNewNode("sea fan")
            fan.setPos(place)
            fan.setH(self.random.uniform(-25, 25))
            fan.setScale(self.random.uniform(0.7, 1.25))
            self._fans[i % FAN_KINDS].instanceTo(fan)

    def _swaying(self, mesh: MeshBuilder) -> Entity:
        """Only its copies are drawn."""
        plant = leaf_entity(self, mesh)
        plant.shader = sea_leaf_shader
        plant.set_shader_input("opacity", 1.0)
        plant.detachNode()
        return plant

    def _add_sponges(self) -> None:
        sponges = MeshBuilder()
        for place, _ in self._pick_ledges(44):
            add_sponge(sponges, self.random, place, self.random.uniform(0.25, 0.50), self.random.choice(SPONGE_COLORS))
        self._show(sponges, 0.03)

    def _add_small_things(self) -> None:
        rng, small = self.random, MeshBuilder()
        for place, _ in self._pick_ledges(26):
            add_urchin(small, rng, place, rng.uniform(0.07, 0.12))
        for i in range(120):
            x, y = rng.uniform(0, GRID_WIDTH), rng.uniform(STEPS_FROM + 0.5, GRID_HEIGHT)
            if is_on_reef(x, y) or abs(x - MIDDLE) < 2.9:
                continue
            place, turn = Vec3(x, 0.02, -y), rng.uniform(0, 2 * pi)
            if i % 4 == 0:
                add_starfish(small, rng, place, rng.uniform(0.10, 0.17))
            else:
                right = Vec3(cos(turn), 0, sin(turn))
                tint = rng.choice(((0.93, 0.80, 0.68), (0.86, 0.52, 0.42), (0.95, 0.92, 0.86)))
                add_scallop(small, place, right, right.cross(Vec3(0, 1, 0)), rng.uniform(0.07, 0.13), tint, ribs=7, detail=2)
        self._show(small, 0.12)

    def _add_amphorae(self) -> None:
        """They lie half in the sand."""
        for i, (x, y) in enumerate(AMPHORAE):
            jar = MeshBuilder()
            add_jar(jar, Vec3(0, 0, 0), 1.35 + 0.15 * i)
            part = show_jars(self, jar)
            part.position = Vec3(x + 0.35, 0.10, -(y + 0.6))
            part.rotation = Vec3(76 + 5 * i, 40 + 115 * i, 0)

    # --- Light and air ---

    def _add_light(self) -> None:
        rng = self.random
        places = [Vec3(rng.uniform(2, GRID_WIDTH - 2), 0, -rng.uniform(STEPS_FROM, GRID_HEIGHT - 2)) for _ in range(SHAFTS)]
        add_light_shafts(self, rng, places, SEA_SUN, SHAFT_LENGTH, (0.25, 0.9), sea_shaft_shader)
        # Where players go up again, more light comes down.
        x, y = RISE_TILE
        places = [Vec3(x + 0.5 + rng.uniform(-0.7, 0.7), 0, -(y + 0.5) + rng.uniform(-0.7, 0.7)) for _ in range(6)]
        add_light_shafts(self, rng, places, SEA_SUN, SHAFT_LENGTH, (0.3, 0.8), sea_shaft_shader)

    def _add_bubbles(self) -> None:
        rng, homes = self.random, []
        for place, _ in self._pick_ledges(9):  # in a few places they come out of the rocks
            homes += [place + Vec3(rng.gauss(0, 0.06), 0, rng.gauss(0, 0.06)) for _ in range(11)]
        x, y = RISE_TILE
        homes += [Vec3(x + 0.5 + rng.gauss(0, 0.5), 0, -(y + 0.5) + rng.gauss(0, 0.5)) for _ in range(34)]
        Bubbles(self, rng, homes, (0.018, 0.055), 7.0)
        dust = [Vec3(rng.uniform(-4, GRID_WIDTH + 4), rng.uniform(1.5, 9), -rng.uniform(4, GRID_HEIGHT + 4)) for _ in range(DUST)]
        Bubbles(self, rng, dust, (0.012, 0.030), 3.0, is_dust=True)


def cover_with_algae(rocks: MeshBuilder) -> None:
    """Under water no stone stays gray: brown, green and pink crusts grow on it."""
    for i, place in enumerate(rocks.vertices):
        shade = rocks.colors[i][0] * (0.55 + 0.45 * max(rocks.normals[i].y, 0))
        green = smooth_noise(place.x * 1.3 + place.y, place.z * 1.3 - place.y, 31)
        pink = max(smooth_noise(place.x * 1.7 - place.y, place.z * 1.7 + place.y, 32) - 0.55, 0) * 2.0
        tint = Vec3(0.80, 0.76, 0.62) * (1 - green) + Vec3(0.52, 0.62, 0.42) * green
        tint = tint * (1 - pink) + Vec3(0.86, 0.50, 0.56) * pink
        rocks.colors[i] = color.rgba(*(part * shade for part in tint), 1)


def dune(x: float, z: float) -> float:
    """How high the sand is. On the map it is flat, and around it there are hills."""
    away = distance_outside_map(x, z) - 1.5
    if away <= 0:
        return 0.0
    is_near = x > GRID_WIDTH or -z > GRID_HEIGHT  # those would hide the map
    return (0.7 if is_near else 3.2) * smooth_noise(x * 0.12 + 20, z * 0.12 + 20, seed=8) * min(away / 8, 1) ** 1.5

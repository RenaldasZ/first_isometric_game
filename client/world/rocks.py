"""The rocks that Polyphemus throws, the piles from which he takes them, and what is left of a broken pillar."""
import random
from functools import cache
from math import cos, pi, sin

from ursina import Entity, Vec3, clamp, color, lerp, time

from client.world.effects import DUST, STONES, CameraShake, Flying, Wave
from client.world.meshes import MeshBuilder
from client.world.pieces import add_rock
from client.world.shaders import stone_shader
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.cave import ROCK_PILES

ROCK_SIZE = 0.50  # tiles
ARC = 0.07  # how high a rock flies, for every tile of its way
PILLAR_IS_HIT_AT = 1.9  # tiles above the ground
SPIN = 260  # degrees per second
PIECES = 26  # of a broken pillar
FALL_GRAVITY = 11.0
STUMP = 0.55  # tiles
HEAP = 1.15  # tiles from its middle to the edge


@cache
def _rock_model(kind: int):
    mesh = MeshBuilder()
    add_rock(mesh, random.Random(60 + kind), Vec3(0, 0, 0), ROCK_SIZE, 18)
    return mesh.build()


def add_rock_piles(parent: Entity) -> None:
    rng, mesh = random.Random(8), MeshBuilder()
    for x, y in ROCK_PILES.values():
        for level, (count, away) in enumerate(((6, 0.62), (3, 0.30), (1, 0.0))):
            for i in range(count):
                angle = 2 * pi * i / count + rng.uniform(-0.2, 0.2) + level
                size = rng.uniform(0.34, 0.48)
                add_rock(mesh, rng, Vec3(x + cos(angle) * away, 0.24 + level * 0.44, -y + sin(angle) * away), size, 14)
    Entity(parent=parent, model=mesh.build(), shader=stone_shader, double_sided=True)


class Rock(Entity):
    """One rock: it rolls from the pile to his hand, flies and breaks. Removes itself."""

    def __init__(self, parent: Entity, kind: int, shake: CameraShake) -> None:
        super().__init__(parent=parent, model=_rock_model(kind % 4), shader=stone_shader, double_sided=True)
        self.shake = shake
        self.start: Vec3 | None = None  # where it left the hand
        self.end = Vec3(0, 0, 0)
        self.flies_for = 1.0
        self.hits_pillar = False
        self.seconds = 0.0  # in the air
        self.has_landed = False

    def let_go(self, end: tuple[float, float], hits_pillar: bool, flies_for: float) -> None:
        self.start, self.flies_for, self.hits_pillar = Vec3(*self.position), max(flies_for, 0.1), hits_pillar
        self.end = to_3d(*end, height=PILLAR_IS_HIT_AT if hits_pillar else ROCK_SIZE / 2)

    def drop(self) -> None:
        """He is beaten and lets it fall."""
        place = Vec3(*self.position)
        self.start, self.flies_for, self.end = place, 0.45, Vec3(place.x, ROCK_SIZE / 2, place.z)

    def fly(self) -> None:
        if self.has_landed or self.start is None:
            return
        self.seconds += time.dt
        part = min(self.seconds / self.flies_for, 1)
        way = self.end - self.start
        up = 4 * ARC * Vec3(way.x, 0, way.z).length() * part * (1 - part)
        self.position = self.start + way * part + Vec3(0, up, 0)
        self.rotation_x += SPIN * time.dt
        self.rotation_z += SPIN * 0.4 * time.dt
        if part == 1:
            self._land()

    def _land(self) -> None:
        self.has_landed = True
        place = Vec3(*self.position)
        Flying(STONES, place)
        sounds.play("boom", place, loudness=0.9, pitch=1.15)
        sounds.play("crack", place, pitch=0.8)
        if not self.hits_pillar:
            Flying(DUST, place)
            Wave(Vec3(place.x, 0.05, place.z), 3.0, 0.5, color.rgb(1, 0.93, 0.78), 0.7)
        self.shake.add(0.22)
        self.enabled = False


@cache
def _piece_model(kind: int):
    mesh = MeshBuilder()
    add_rock(mesh, random.Random(80 + kind), Vec3(0, 0, 0), 1.0, 12)
    return mesh.build()


class Rubble(Entity):
    """A pillar that has just been broken: its pieces fall and stay in a heap."""

    def __init__(self, parent: Entity, middle: Vec3, height: float, seed: int, is_old: bool) -> None:
        """is_old: it broke before the player came, so everything already lies on the ground."""
        super().__init__(parent=parent, position=middle)
        rng = random.Random(seed)
        self.seconds = 99.0 if is_old else 0.0
        self.pieces = []
        stump = MeshBuilder()
        for i in range(9):
            angle, away = 2 * pi * i / 8, 0.0 if i == 8 else 0.42
            add_rock(stump, rng, Vec3(cos(angle) * away, STUMP * rng.uniform(0.25, 0.65), sin(angle) * away), rng.uniform(0.42, 0.55), 12)
        Entity(parent=self, model=stump.build(), shader=stone_shader, double_sided=True)
        for i in range(PIECES):
            size = rng.uniform(0.16, 0.44)
            up = 0.4 + (height - 0.5) * i / PIECES
            angle, away = rng.uniform(0, 2 * pi), HEAP * rng.uniform(0.25, 1) ** 0.6
            lies = Vec3(cos(angle) * away, size * 0.45 + 0.42 * max(1 - away / 0.8, 0), sin(angle) * away)
            starts = Vec3(cos(angle) * 0.25, up, sin(angle) * 0.25)
            piece = Entity(parent=self, model=_piece_model(i % 5), scale=size, shader=stone_shader, double_sided=True)
            falls_for = (2 * max(starts.y - lies.y, 0.05) / FALL_GRAVITY) ** 0.5 + rng.uniform(0, 0.12)
            self.pieces.append((piece, starts, lies, falls_for, Vec3(rng.uniform(-300, 300), rng.uniform(0, 360), rng.uniform(-300, 300))))
        self.refresh()
        if not is_old:
            for level in (0.3, height * 0.5, height * 0.85):
                Flying(DUST, middle + Vec3(0, level, 0))
            Flying(STONES, middle + Vec3(0, height * 0.6, 0))
            for after, pitch in ((0.0, 0.6), (0.22, 0.75), (0.45, 0.65), (0.62, 0.9)):
                sounds.play("fall", middle, pitch=pitch, after=after)
            sounds.play("stone", middle, loudness=1.5, pitch=0.7)

    def refresh(self) -> None:
        if self.seconds > 100:
            return
        self.seconds += time.dt if self.seconds < 50 else 100
        for piece, starts, lies, falls_for, turns in self.pieces:
            part = clamp(self.seconds / falls_for, 0, 1)
            piece.position = Vec3(lerp(starts.x, lies.x, part), lerp(starts.y, lies.y, part * part), lerp(starts.z, lies.z, part))
            piece.rotation = turns * part
        if 1.5 < self.seconds < 50:
            self.seconds = 101.0

"""The light that shines out of the ground while the heavy stone is up."""
from math import cos, pi, sin

from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, camera, clamp, color, time

from client.world.cleanup import set_enabled
from client.world.effects import GLORY, Flying
from client.world.light import SUN_VIEW

TINT = (1.0, 0.82, 0.42)
BEAM_HEIGHT, BEAM_BOTTOM, BEAM_TOP = 3.4, 0.75, 1.25  # tiles
SPARKLE_EVERY = 0.5  # seconds
SIDES = 40
LEVELS, COLUMNS = 14, 12  # of the small pieces of the beam


class GiftLight(Entity):
    def __init__(self, place: Vec3, pit: Vec3) -> None:
        """place: where the gift comes out. pit: the middle of the dark hole that the stone leaves."""
        super().__init__(position=place, enabled=False)
        self.pit = self._part(_fading_disc(full=0.62), 4)
        self.pit.position, self.pit.scale = pit - place + Vec3(0, 0.02, 0), (1.45, 1, 1.1)
        self.glow = self._part(_fading_disc(), 5)
        self.glow.position, self.glow.scale = (0, 0.04, 0), 1.5
        self.beams = [self._part(_beam(), 6) for _ in range(2)]
        self.beams[1].scale = (0.45, 0.8, 1)
        for beam in self.beams:
            beam.rotation_y = camera.rotation_y
        self._next_sparkle = 0.0

    def _part(self, model: Mesh, order: int) -> Entity:
        part = Entity(parent=self, model=model, double_sided=True)
        part.setTransparency(TransparencyAttrib.MAlpha)
        part.setDepthWrite(False)
        part.setBin("fixed", order)
        part.hide(SUN_VIEW)
        return part

    def show(self, openness: float, strength: float) -> None:
        """openness: how much of the hole is seen. strength: of the light. Both from 0 to 1."""
        set_enabled(self, openness > 0.01)
        if not self.enabled:
            return
        now = time.monotonic()
        breath = strength * (0.9 + 0.1 * sin(now * 5))
        self.pit.color = color.rgba(0.05, 0.035, 0.02, 0.85 * clamp(openness * 2, 0, 1))
        self.glow.color = color.rgba(*TINT, 0.75 * breath)
        for beam, part in zip(self.beams, (0.55, 0.6)):
            beam.color = color.rgba(*TINT, part * breath)
        if strength > 0.5 and now >= self._next_sparkle:
            self._next_sparkle = now + SPARKLE_EVERY
            Flying(GLORY, self.position + Vec3(0, 0.06, 0))


def _beam() -> Mesh:
    """A flat picture of light that is always turned to the camera: strongest in the middle and at the ground."""
    vertices, colors, triangles = [], [], []
    for level in range(LEVELS + 1):
        up = level / LEVELS
        width = BEAM_BOTTOM + (BEAM_TOP - BEAM_BOTTOM) * up
        for column in range(COLUMNS + 1):
            across = 2 * column / COLUMNS - 1
            vertices.append(Vec3(across * width, up * BEAM_HEIGHT, 0))
            colors.append(color.rgba(1, 1, 1, cos(across * pi / 2) ** 2 * (1 - up) ** 1.6 * min(1, 0.35 + up * 9)))
    for level in range(LEVELS):
        for column in range(COLUMNS):
            a = level * (COLUMNS + 1) + column
            b = a + COLUMNS + 1
            triangles += [a, a + 1, b, a + 1, b + 1, b]
    return Mesh(vertices=vertices, colors=colors, triangles=triangles)


def _fading_disc(full: float = 0.0) -> Mesh:
    """full: the part of the radius inside which it does not fade."""
    vertices, colors, triangles = [Vec3(0, 0, 0)], [color.rgba(1, 1, 1, 1)], []
    for radius, strength in ((max(full, 0.01), 1), (1, 0)):
        for i in range(SIDES):
            angle = 2 * pi * i / SIDES
            vertices.append(Vec3(cos(angle) * radius, 0, sin(angle) * radius))
            colors.append(color.rgba(1, 1, 1, strength))
    for i in range(SIDES):
        a, b = 1 + i, 1 + (i + 1) % SIDES
        triangles += [0, a, b, a, a + SIDES, b, b, a + SIDES, b + SIDES]
    return Mesh(vertices=vertices, colors=colors, triangles=triangles)

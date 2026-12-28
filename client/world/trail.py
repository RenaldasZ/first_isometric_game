"""A pale trace in the air behind a quick weapon. It makes a strong blow easier to see."""
from panda3d.core import TransparencyAttrib
from ursina import Entity, Mesh, Vec3, clamp, color, scene, time

from client.world.light import SUN_VIEW

LIFE = 0.16  # seconds that the trace stays
SLOW, FAST = 5.0, 13.0  # tiles per second: a slower weapon leaves nothing, a faster one the brightest trace
BRIGHTEST = 0.5
SMOOTHER = 3  # parts between two frames, so the trace is round and not made of corners


class Trail(Entity):
    """Follows two points of a weapon and fills the place between them."""

    def __init__(self) -> None:
        super().__init__(model=Mesh(vertices=[Vec3(0, 0, 0)] * 3, triangles=[0, 1, 2]), double_sided=True, enabled=False)
        self.setTransparency(TransparencyAttrib.MAlpha)
        self.setDepthWrite(False)
        self.setBin("fixed", 6)
        self.hide(SUN_VIEW)
        self.samples: list[tuple[float, Vec3, Vec3, float]] = []  # age, both points and how bright

    def follow(self, weapon, inner: Vec3, outer: Vec3, is_quick_blow: bool) -> None:
        """inner and outer: the two points, as seen from the weapon."""
        self.samples = [(age + time.dt, a, b, bright) for age, a, b, bright in self.samples if age + time.dt < LIFE]
        if is_quick_blow or self.samples:
            low, high = (Vec3(*scene.getRelativePoint(weapon, point)) for point in (inner, outer))
            bright = 0.0
            if self.samples and time.dt:
                bright = clamp(((high - self.samples[-1][2]).length() / time.dt - SLOW) / (FAST - SLOW), 0, 1)
            self.samples.append((0.0, low, high, bright if is_quick_blow else 0.0))
        self.enabled = len(self.samples) > 2 and any(sample[3] for sample in self.samples)
        if self.enabled:
            self._draw()

    def _draw(self) -> None:
        vertices, colors = [], []
        last = len(self.samples) - 1
        for i in range(last * SMOOTHER + 1):
            index, part = min(i // SMOOTHER, last - 1), i / SMOOTHER - min(i // SMOOTHER, last - 1)
            (age, *_, bright), (next_age, *_, next_bright) = self.samples[index], self.samples[index + 1]
            strength = (bright + (next_bright - bright) * part) * (1 - (age + (next_age - age) * part) / LIFE)
            for which, share in ((1, 0.15), (2, 1.0)):
                vertices.append(self._between(index, part, which))
                colors.append(color.rgba(1.0, 0.97, 0.88, BRIGHTEST * max(strength, 0) * share))
        self.model.vertices, self.model.colors = vertices, colors
        self.model.triangles = [2 * i + corner for i in range(len(vertices) // 2 - 1) for corner in (0, 1, 2, 1, 3, 2)]
        self.model.generate()

    def _between(self, index: int, part: float, which: int) -> Vec3:
        """On a smooth curve through the places that were really seen."""
        a, b, c, d = (self.samples[min(max(index + i, 0), len(self.samples) - 1)][which] for i in (-1, 0, 1, 2))
        return (
            b * 2 + (c - a) * part + (a * 2 - b * 5 + c * 4 - d) * part ** 2 + (b * 3 - a - c * 3 + d) * part ** 3
        ) * 0.5

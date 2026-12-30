"""Two small squares beside the HP bar: the strong blows, their keys, and how long to wait for each of them."""
from collections.abc import Callable
from math import ceil, cos, radians, sin

from ursina import Entity, Mesh, Text, Vec3, color

from client.config import GOLD_COLOR
from client.ui.lettering import TITLE_FONT
from client.world.cleanup import destroy_all, set_enabled
from shared.units import Weapon

KEYS = ("q", "r")
SIZE = 0.062
GAP = 0.008

Line = list[tuple[float, float]]  # points from -1 to 1


def _arc(start: float, end: float, radius: float = 0.8, middle: tuple[float, float] = (0, 0)) -> Line:
    """Degrees; 0 = up, 90 = to the right."""
    angles = [radians(start + (end - start) * i / 20) for i in range(21)]
    return [(middle[0] + sin(a) * radius, middle[1] + cos(a) * radius) for a in angles]


def _arrow(x: float, y: float, way: float, size: float = 0.34) -> Line:
    """Its point is at this place. way: degrees."""
    left, right = radians(way + 150), radians(way - 150)
    return [(x + sin(left) * size, y + cos(left) * size), (x, y), (x + sin(right) * size, y + cos(right) * size)]


PICTURES: dict[Weapon, tuple[list[Line], list[Line]]] = {
    "trident": (
        [[(-0.75, -0.75), (0.75, 0.75)], _arrow(0.75, 0.75, 45, 0.5)],
        [_arc(-80, 80, 0.95, (0, -0.45)), _arrow(-0.93, -0.30, 190), [(0, -0.6), (0.62, 0.02)]],
    ),
    "axe": (
        [_arc(-110, 110, 0.75, (0, -0.1)), _arrow(-0.70, -0.37, 160), _arc(-60, 60, 0.4, (0, -0.1))],
        [[(0, 0.85), (0, 0.05)], _arrow(0, -0.05, 180, 0.4), [(-0.85, -0.4), (-0.4, -0.6), (-0.1, -0.35), (0.2, -0.7), (0.5, -0.4), (0.85, -0.6)]],
    ),
    "swords": (
        [[(-0.7, -0.7), (0.7, 0.7)], [(0.7, -0.7), (-0.7, 0.7)], [(-0.7, -0.35), (-0.35, -0.7)], [(0.7, -0.35), (0.35, -0.7)]],
        [_arc(10, 165, 0.75), _arrow(0.13, 0.74, 280), _arc(190, 345, 0.75), _arrow(-0.13, -0.74, 100)],
    ),
}


class SkillSlots(Entity):
    def __init__(self, parent: Entity, right: Vec3) -> None:
        """right: the middle of the right edge."""
        super().__init__(parent=parent, position=right)
        self.weapon: Weapon | None = None
        self.shades: list[Entity] = []
        self.waits: list[Text] = []
        self.pictures: list[Entity] = []

    def show(self, weapon: Weapon | None, seconds_left: Callable[[int], tuple[float, float]]) -> None:
        """weapon: None = the player knows no strong blows. seconds_left(slot): and out of how many."""
        set_enabled(self, weapon in PICTURES)
        if weapon not in PICTURES:
            return
        if weapon != self.weapon:
            self.weapon = weapon
            self._make()
        for slot, (shade, wait) in enumerate(zip(self.shades, self.waits)):
            left, whole = seconds_left(slot)
            shade.scale_y = SIZE * min(max(left / whole, 0), 1)
            set_enabled(self.pictures[slot], left <= 0)  # a number would be hard to read on it
            text = str(ceil(left)) if left > 0 else ""
            if wait.text != text:
                wait.text = text

    def _make(self) -> None:
        for child in list(self.children):
            destroy_all(child)
        self.shades, self.waits, self.pictures = [], [], []
        for slot, lines in enumerate(PICTURES[self.weapon]):
            x = (slot - 1) * (SIZE + GAP) - SIZE / 2
            Entity(parent=self, model="quad", color=color.rgba(0, 0, 0, 0.55), position=(x, 0, 1), scale=SIZE)
            picture = Entity(parent=self, position=(x + 0.004, 0.004, 0), scale=SIZE * 0.34)
            self.pictures.append(picture)
            for line in lines:
                Entity(
                    parent=picture, model=Mesh(vertices=[Vec3(*point, 0) for point in line], mode="line", thickness=2.5),
                    color=color.hex(GOLD_COLOR),
                )
            self.shades.append(Entity(
                parent=self, model="quad", color=color.rgba(0, 0, 0, 0.72), origin=(0, -0.5),
                position=(x, -SIZE / 2, -0.1), scale=(SIZE, 0),
            ))
            self.waits.append(Text("", parent=self, origin=(0, 0), position=(x, 0, -0.3), scale=1.1, font=TITLE_FONT))
            Text(KEYS[slot].upper(), parent=self, origin=(0, 0), position=(x - SIZE * 0.34, -SIZE * 0.32, -0.2), scale=0.75, font=TITLE_FONT)

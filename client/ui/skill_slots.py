"""Small squares beside the HP bar: the strong blows and the wave, their keys, and how long to wait for each of them."""
from collections.abc import Callable
from math import ceil, cos, radians, sin

from ursina import Entity, Mesh, Text, Vec3, color

from client.config import GOLD_COLOR
from client.ui.frames import DARK, GOLD, Frame
from client.ui.lettering import TITLE_FONT
from client.world.cleanup import destroy_all, set_enabled
from shared.units import Weapon

KEYS = ("q", "r", "t")  # the last one is for the wave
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
PICTURE_OF_WAVE: list[Line] = [
    [(-0.9, -0.55), (-0.45, -0.35), (-0.15, 0.15), *_arc(-60, 150, 0.42, (0.28, 0.28))],
    [(-0.9, -0.85), (-0.45, -0.70), (0.0, -0.85), (0.45, -0.70), (0.9, -0.85)],
]


class SkillSlots(Entity):
    def __init__(self, parent: Entity, right: Vec3) -> None:
        """right: the middle of the right edge."""
        super().__init__(parent=parent, position=right)
        self.shown: tuple[Weapon, tuple[int, ...]] | None = None  # the weapon, and which squares
        self.shades: list[Entity] = []
        self.waits: list[Text] = []
        self.pictures: list[Entity] = []

    def show(
        self, weapon: Weapon | None, slots: tuple[int, ...], seconds_left: Callable[[int], tuple[float, float]]
    ) -> None:
        """slots: which of KEYS the player can use. seconds_left(slot): and out of how many."""
        has_any = weapon in PICTURES and bool(slots)
        set_enabled(self, has_any)
        if not has_any:
            return
        if (weapon, slots) != self.shown:
            self.shown = weapon, slots
            self._make(weapon, slots)
        for slot, shade, wait, picture in zip(slots, self.shades, self.waits, self.pictures):
            left, whole = seconds_left(slot)
            shade.scale_y = SIZE * min(max(left / whole, 0), 1) * 0.94
            set_enabled(picture, left <= 0)  # a number would be hard to read on it
            text = str(ceil(left)) if left > 0 else ""
            if wait.text != text:
                wait.text = text

    def _make(self, weapon: Weapon, slots: tuple[int, ...]) -> None:
        for child in list(self.children):
            destroy_all(child)
        self.shades, self.waits, self.pictures = [], [], []
        for i, slot in enumerate(slots):
            lines = (*PICTURES[weapon], PICTURE_OF_WAVE)[slot]
            x = (i - len(slots) + 1) * (SIZE + GAP) - SIZE / 2
            Frame(self, (SIZE, SIZE), Vec3(x, 0, 1))
            picture = Entity(parent=self, position=(x, 0.003, 0), scale=SIZE * 0.32)
            self.pictures.append(picture)
            for line in lines:
                Entity(
                    parent=picture, model=Mesh(vertices=[Vec3(*point, 0) for point in line], mode="line", thickness=2.5),
                    color=color.hex(GOLD_COLOR),
                )
            self.shades.append(Entity(
                parent=self, model="quad", color=color.rgba(0, 0, 0, 0.72), origin=(0, -0.5),
                position=(x, -SIZE / 2, -0.1), scale=(SIZE - 0.006, 0),
            ))
            self.waits.append(Text("", parent=self, origin=(0, 0), position=(x, 0, -0.3), scale=1.1, font=TITLE_FONT))
            place = Vec3(x, -SIZE / 2 - 0.002, -0.2)  # the key is on the lower edge
            Frame(self, (0.024, 0.022), place, fill=color.rgba(DARK[0], DARK[1], DARK[2], 1), line_color=GOLD, line=0.0015, roundness=0.006)
            Text(KEYS[slot].upper(), parent=self, origin=(0, 0), position=place + Vec3(0, 0, -0.1), scale=0.62, font=TITLE_FONT)

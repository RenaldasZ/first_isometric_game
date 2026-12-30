"""The seven young men and seven young women from Athens. They only sit in the dark, cheer or sail away, so they are simpler than a Character."""
import random
from math import atan2, cos, degrees, pi, sin

from ursina import Entity, Vec3

from client.config import ATHENIAN_MAN_MODEL, ATHENIAN_WOMAN_MODEL
from client.world.bodies import make_person
from client.world.cleanup import set_enabled
from client.world.hay import STRAW_SIZE
from client.world.light import SUN_VIEW
from client.world.looks import Look
from client.world.meshes import MeshBuilder
from client.world.plants import add_leaves, leaf_entity
from client.world.shapes import to_3d

SKINS = ((0.56, 0.29, 0.165), (0.50, 0.25, 0.14), (0.60, 0.33, 0.20), (0.44, 0.215, 0.12))
HAIRS = ((0.045, 0.028, 0.018), (0.085, 0.048, 0.026), (0.150, 0.088, 0.044), (0.030, 0.022, 0.018), (0.20, 0.115, 0.050))
CLOTHS = (  # wool as it is, or colored with roots and flowers
    (0.42, 0.37, 0.28), (0.30, 0.25, 0.18), (0.40, 0.26, 0.10), (0.30, 0.10, 0.065), (0.20, 0.24, 0.20), (0.46, 0.42, 0.34), (0.16, 0.20, 0.26),
)
OLD_STRAW = (0.62, 0.48, 0.25)
TRIM = (0.13, 0.070, 0.035)
PEOPLE = 14
SEEN_FROM = 26.0  # tiles, along x and y together
STRAWS, MAT_LONG, MAT_WIDE = 260, 0.52, 0.42  # in one mat; tiles


def look_of_athenian(number: int) -> Look:
    """The same for every player. Every second one is a woman."""
    rng, is_woman = random.Random(100 + number), number % 2 == 1
    wears = ("face", "skirt", "belt", "tunic", rng.choice(("hair", "short_hair")) if is_woman else "short_hair", "body")
    return Look(
        scale=rng.uniform(0.95, 1.03), model=ATHENIAN_WOMAN_MODEL if is_woman else ATHENIAN_MAN_MODEL, skin=SKINS[number // 2 % len(SKINS)],
        cloth=CLOTHS[number % len(CLOTHS)], trim=TRIM, hair=HAIRS[number * 2 % len(HAIRS)], wears=wears, make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    )


class Person(Entity):
    height = 1.7

    def __init__(self, parent: Entity, number: int) -> None:
        super().__init__(parent=parent)
        look = look_of_athenian(number)
        self.number = number
        self.scale = look.scale
        self.body = make_person(look)
        self.body.reparentTo(self)
        for name in ("hair", "short_hair", "face", "belt"):  # more than half of all triangles, and nobody misses them in a shadow
            for part in self.body.findAllMatches(f"**/{name}"):
                part.hide(SUN_VIEW)
        self.movement = ""

    def stand_at(self, place: Vec3, toward: tuple[float, float], movement: str) -> None:
        """toward: x and y on the map. Everybody begins the movement at another moment."""
        self.position = place
        self.rotation_y = degrees(atan2(toward[0], -toward[1]))
        if movement != self.movement:
            self.body.stop()
            for name in self.body.getAnimNames():
                self.body.setControlEffect(name, float(name == movement))
            last = self.body.getNumFrames(movement) - 1
            control = self.body.getAnimControl(movement)
            self.body.setPlayRate(random.Random(self.number).uniform(0.9, 1.1), movement)
            control.pose(self.number * 37 % last)
            self.body.loop(movement, restart=False, fromFrame=0, toFrame=last - 1)
            self.movement = movement


class Crowd(Entity):
    """Call add_person() until is_whole."""

    def __init__(self) -> None:
        super().__init__()
        self.people: list[Person] = []

    @property
    def is_whole(self) -> bool:
        return len(self.people) == PEOPLE

    def add_person(self) -> None:
        self.people.append(Person(self, len(self.people)))

    def show_near(self, middle: Vec3, are_here: bool = True) -> None:
        """Whoever is outside the picture would still take time."""
        for person in self.people:
            place = person.getPos(self)
            set_enabled(person, are_here and abs(place.x - middle.x) + abs(place.z - middle.z) < SEEN_FROM)


def add_mats(parent: Entity, places: list[tuple[float, float]]) -> Entity:
    """Old straw on a stone floor, under everybody who sits."""
    rng, mesh = random.Random(8), MeshBuilder()
    for x, y in places:
        middle = to_3d(x - 0.5, y - 0.5)

        spots = []
        for _ in range(STRAWS):
            angle, away = rng.uniform(0, 2 * pi), rng.random() ** 0.6
            spots.append(middle + Vec3(cos(angle) * MAT_LONG * away, 0.012 + 0.03 * rng.random() * (1 - away), sin(angle) * MAT_WIDE * away))
        add_leaves(mesh, rng, spots, middle - Vec3(0, 3, 0), OLD_STRAW, rise=0, sway=0, **STRAW_SIZE)
    return leaf_entity(parent, mesh)

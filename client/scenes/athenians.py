"""What the young people from Athens do: they sit behind Theseus in the dark, cheer before the palace, and sail away in his ship."""
from ursina import Vec3, time

from client.world.crowd import Crowd, Person, add_mats
from client.world.crete_ground import crete_height
from client.world.shapes import to_3d
from client.world.ship import SEATS, TURN, Ship
from client.world.speech_bubble import SpeechBubble
from shared.crete import CROWD, THESEUS_CROWD_TILE
from shared.quests import Quest

# x and y on the map where each of them sits, and where they look. They sit along the walls of the deepest room, see STRAW in shared/labyrinth.py.
IN_DARK: tuple[tuple[tuple[float, float], tuple[float, float]], ...] = (
    *(((28.42, 31.55 + i * 0.68), (1, 0.12 * (i % 3 - 1))) for i in range(6)),
    ((29.30, 35.55), (0.15, -1)), ((30.05, 35.60), (0, -1)), ((30.75, 35.55), (-0.2, -1)),
    ((32.62, 31.60), (-1, 0.25)), ((32.60, 32.35), (-1, 0.1)), ((32.05, 31.42), (-0.2, 1)),
    ((29.15, 32.05), (0.4, 1)), ((29.10, 34.45), (1, -0.3)),
)
CALL, CALLS_FOR, CALLS_EVERY = "Tesėjas!", 1.5, 1.05  # seconds
CALLERS = (2, 9, 5, 12, 0, 7)  # who calls, in turn
ABOARD = 10  # so many are seen in the ship; the others sit lower


class AtheniansInDark:
    def __init__(self) -> None:
        self.crowd = Crowd()
        add_mats(self.crowd, [place for place, _ in IN_DARK])

    def add_person(self) -> None:
        self.crowd.add_person()
        person = self.crowd.people[-1]
        (x, y), toward = IN_DARK[person.number]
        person.stand_at(to_3d(x - 0.5, y - 0.5), toward, "sit_scared")

    def refresh(self, quest: Quest, middle: Vec3) -> None:
        self.crowd.show_near(middle, are_here=not quest.is_free)


class AtheniansOnCrete:
    def __init__(self) -> None:
        self.crowd = Crowd()
        self.ship = Ship(self.crowd)
        self.bubbles: list[SpeechBubble] = []
        self.age = 0.0
        self._where = ""

    def add_person(self) -> None:
        self.crowd.add_person()

    def refresh(self, quest: Quest, middle: Vec3, is_quiet: bool) -> None:
        """is_quiet: somebody talks, and nothing may cover the words."""
        self.age += time.dt
        has_ship = quest.is_free and quest.asterius != "sailed"
        self.ship.enabled = has_ship
        if has_ship:
            self.ship.rock()
        where = "" if not has_ship else "ship" if quest.is_leaving_crete else "palace"
        if where != self._where:
            self._where = where
            for person in self.crowd.people:
                self._send(person, where)
        self.crowd.show_near(middle, are_here=bool(where))
        if where == "ship":
            for person in self.crowd.people:
                self._seat(person)
        self._call(where == "palace" and quest.asterius in ("led", "cheered") and not is_quiet)

    def _send(self, person: Person, where: str) -> None:
        if where == "palace":
            x, y = CROWD[person.number]
            hero = THESEUS_CROWD_TILE[0] + 0.5 - x, THESEUS_CROWD_TILE[1] + 0.5 - y
            person.stand_at(Vec3(x, crete_height(x, -y), -y), hero, "cheer_both" if person.number % 3 == 0 else "cheer")
        elif where == "ship":
            person.stand_at(Vec3(0, 0, 0), (0, 1), "sit_scared")

    def _seat(self, person: Person) -> None:
        """The ship carries them."""
        if person.number >= ABOARD:
            person.enabled = False
            return
        x, along = SEATS[person.number]
        person.position = self.crowd.getRelativePoint(self.ship, Vec3(x, 0.36, along))
        person.rotation = Vec3(self.ship.rotation_x, TURN + (-65 if x > 0 else 65), self.ship.rotation_z)

    def _call(self, is_loud: bool) -> None:
        while len(self.bubbles) < 2:
            self.bubbles.append(SpeechBubble())
        for i, bubble in enumerate(self.bubbles):
            since = self.age - i * CALLS_EVERY
            person = self.crowd.people[CALLERS[(int(since // (2 * CALLS_EVERY)) * 2 + i) % len(CALLERS)]]
            is_calling = is_loud and person.enabled and since % (2 * CALLS_EVERY) < CALLS_FOR
            bubble.refresh(CALL if is_calling else "", person.position + Vec3(0, person.height + 0.5, 0))

    def forget(self) -> None:
        for bubble in self.bubbles:
            bubble.remove()
        self.bubbles = []

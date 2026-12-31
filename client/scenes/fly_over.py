"""Daedalus and Icarus fly away from Crete, over the heads of everybody on the shore."""
from dataclasses import replace
from math import atan2, degrees, sin

from ursina import Entity, Vec3, clamp, time

from client.scenes.flight import Curve
from client.world.bodies import loop, make_person
from client.world.cleanup import set_enabled
from client.world.looks import look_of
from client.world.sounds import sounds
from client.world.speech_bubble import SpeechBubble
from shared.quests import Quest

WAY = (  # x and y on the map, and the height above the sea; tiles
    (27.0, 4.0, 11.5), (24.0, 12.0, 10.5), (21.0, 20.0, 9.0), (19.0, 28.0, 7.0), (19.5, 36.0, 5.6), (22.0, 45.0, 5.8), (26.0, 56.0, 7.5), (31.0, 70.0, 10.0),
)
SPEED = 5.4  # tiles per second
BEHIND, HIGHER = 2.7, 1.5  # Icarus: tiles after his father, and above him
BEAT = 0.95  # seconds, see tools/icarus_moves.py
CALLS_AT, CALLS_FOR = 27.0, 3.2  # tiles of the way, seconds
CALL = "Žemiau, Ikarai!"
SEEN_FROM_Y, WATCHED_UNTIL = 25.5, 52.0  # y where the player sees them; tiles of the way
VIEW = 11.0  # tiles from top to bottom


class FlyOver(Entity):
    def __init__(self) -> None:
        super().__init__()
        self.way = Curve(list(WAY))
        self.is_over = False
        self.gone = 0.0  # tiles; of the father
        self.age = 0.0
        self.is_on = False
        son, father = look_of("icarus", None), look_of("daedalus", None)
        looks = (  # an apron with tools is too heavy for the sky
            replace(father, wears=(*(part for part in father.wears if part not in ("apron", "tools")), "wings")),
            replace(son, wears=tuple(part for part in son.wears if part != "broken_rod")),
        )
        self.fliers = [Entity(parent=self), Entity(parent=self)]
        self.bodies = []  # a body that nobody keeps loses its movements
        for i, (flier, its_look) in enumerate(zip(self.fliers, looks)):
            body = make_person(its_look)
            body.reparentTo(flier)
            self.bodies.append(body)
            flier.scale = its_look.scale
            for name in body.getAnimNames():
                body.setControlEffect(name, float(name == "fly"))
            body.setPlayRate(1.0 + 0.07 * i, "fly")  # the young one is in a hurry
            loop(body, "fly")
            set_enabled(flier, False)
        self.bubble: SpeechBubble | None = None
        self._beats = 0

    @property
    def is_watched(self) -> bool:
        return self.is_on and self.gone < WATCHED_UNTIL

    @property
    def clears_air(self) -> float:
        """From 0 to 1: they fly far over the sea."""
        return clamp(min(self.gone - 15, self.way.length - self.gone) / 8, 0, 1) if self.is_on else 0.0

    @property
    def looks_at(self) -> tuple[float, float]:
        """The camera looks down, so behind somebody in the air it sees the ground that is farther away."""
        x, y, height = self.way.at(self.gone)
        return x - (height - 1) * 1.22, y - (height - 1) * 1.22

    def refresh(self, quest: Quest, player_y: float, may_begin: bool) -> None:
        """Call it every frame on Crete."""
        if quest.asterius == "asked" and not self.is_on and not self.is_over and may_begin and player_y > SEEN_FROM_Y:
            self.is_on = True
        if not self.is_on:
            return
        self.age += time.dt
        self.gone += SPEED * time.dt
        for i, flier in enumerate(self.fliers):
            gone = self.gone - i * BEHIND
            set_enabled(flier, 0 < gone < self.way.length)
            x, y, height = self.way.at(gone)
            dx, dy = self.way.heading(clamp(gone, 0, self.way.length))
            # The young one goes up and down more than he should.
            wave = 0.12 * sin(self.age * 2.2) if i == 0 else 0.45 * sin(self.age * 1.5)
            flier.position = Vec3(x + i * 0.9, height + i * HIGHER + wave, -y)
            flier.rotation = Vec3(0, degrees(atan2(dx, -dy)), (4 if i else 2) * sin(self.age * 1.3 + i))
        if self.age / BEAT > self._beats:
            self._beats += 1
            sounds.play("whoosh", Vec3(self.fliers[0].x, 0, self.fliers[0].z), loudness=0.45, pitch=0.5)
        since_call = (self.gone - CALLS_AT) / SPEED
        if 0 <= since_call and not self.bubble:
            self.bubble = SpeechBubble()
        if self.bubble:
            self.bubble.refresh(CALL if since_call < CALLS_FOR else "", self.fliers[0].position + Vec3(0, 1.9, 0))
        if self.gone - BEHIND > self.way.length:
            self.stop()
            self.is_over = True

    def stop(self) -> None:
        self.is_on, self.gone, self.age, self._beats = False, 0.0, 0.0, 0
        for flier in self.fliers:
            set_enabled(flier, False)
        if self.bubble:
            self.bubble.remove()
            self.bubble = None

    def forget(self) -> None:
        """Another player comes."""
        self.stop()
        self.is_over = False

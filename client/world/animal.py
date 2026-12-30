"""What all animals of the game share: the body and how one movement turns into another."""
from collections import defaultdict
from collections.abc import Callable
from math import atan2, degrees
from pathlib import Path

from direct.actor.Actor import Actor
from panda3d.core import Filename
from ursina import Entity, clamp, time

from client.core.unit import Unit
from client.world.bodies import send_to_graphics_card
from client.world.cleanup import destroy_all
from client.world.shaders import fur_shader
from client.world.shapes import to_3d

# Bodies for the next ones, because making one takes long.
_spare: defaultdict[Path, list[Actor]] = defaultdict(list)


def make_body(model: Path) -> Actor:
    body = Actor(Filename.fromOsSpecific(str(model)))
    body.setAttrib(fur_shader)
    body.setTwoSided(True)
    body.setH(180)  # the model itself faces -z
    body.setBlend(animBlend=True, frameBlend=True)
    body.setShaderInput("walking", 0.0)
    body.setShaderInput("flash", 0.0)
    body.setShaderInput("bare_color", (0, 0, 0, 0))
    return body


class Animal(Entity):
    """Has the same `unit`, `height`, `refresh` and `remove` as a Character. A child class chooses the movements."""

    model_file: Path
    make_body: Callable[[Path], Actor] = staticmethod(make_body)
    size = 1.0  # compared with the model
    height = 0.95
    half_width = 0.6  # for the mouse
    turn_speed = 9
    loops: dict[str, float] = {}  # movement: how fast it is played
    stepping: tuple[str, ...] = ()  # those of them in which it walks
    once: tuple[str, ...] = ()  # movements that end
    first_move = "idle"

    @classmethod
    def prepare(cls, count: int) -> None:
        """Make the bodies before they are needed: later it would stop the picture for a moment."""
        while len(_spare[cls.model_file]) < count:
            body = cls.make_body(cls.model_file)
            send_to_graphics_card(body)
            _spare[cls.model_file].append(body)

    def __init__(self, unit: Unit) -> None:
        super().__init__()
        self.unit = unit
        spare = _spare[self.model_file]
        self.body = spare.pop() if spare else self.make_body(self.model_file)
        self.body.reparentTo(self)
        self.body.setScale(self.size)
        for name, rate in self.loops.items():
            # Longer legs make longer steps, so they move slower.
            self.body.setPlayRate(rate / self.size if name in self.stepping else rate, name)
            last = self.body.getNumFrames(name) - 1
            self.body.loop(name, fromFrame=0, toFrame=last - 1)
        self.amounts = dict.fromkeys((*self.loops, *self.once), 0.0)  # how much of every movement is visible
        self.move = self.first_move
        self.amounts[self.move] = 1.0
        self.has_no_signs = False  # the same as in Character
        self.is_highlighted = False  # the mouse is over it
        self.rotation_y = self._wanted_rotation()

    def refresh(self) -> None:
        self.position = to_3d(*self.unit.position)
        turn = (self._wanted_rotation() - self.rotation_y + 180) % 360 - 180  # the shorter way
        if self.unit.is_alive:
            self.rotation_y += turn * min(1, time.dt * self.turn_speed)

    def remove(self) -> None:
        self.body.stop()
        for name in self.amounts:
            self.body.setControlEffect(name, 0.0)
        self.body.detachNode()
        _spare[self.model_file].append(self.body)
        destroy_all(self)

    def _choose_movement(self) -> str:
        raise NotImplementedError

    def _blend_movements(self, wanted: str) -> None:
        change = time.dt * self._change_speed(wanted)
        for name, amount in self.amounts.items():
            self.amounts[name] = amount + clamp((name == wanted) - amount, -change, change)
        whole = sum(self.amounts.values())
        for name, amount in self.amounts.items():
            self.body.setControlEffect(name, amount / whole)
        self.move = wanted

    def _change_speed(self, wanted: str) -> float:
        """How fast this movement takes the place of the others; 1 = in a second."""
        return 3 if wanted in ("idle", "walk") else 9

    def _wanted_rotation(self) -> float:
        dx, dy = self.unit.looks_toward
        return degrees(atan2(dx, -dy))

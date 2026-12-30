"""How a wild boar thinks: graze in peace, and when somebody hits it, scrape the ground and charge.

A charge goes straight to where the player was. Whoever steps aside is safe, and the boar is dizzy for a moment.
"""
import random

from server.charger import STROLL_DISTANCE, Charger
from server.world import Unit, World
from shared.units import SCRAPE_TIME, distance
from shared.world import DIRECTION_VECTORS, Tile

STROLL_PAUSE = (5.0, 14.0)  # seconds; most of the time it digs for roots
CHARGES_FROM = 6.0  # tiles; from farther away it runs closer first
GIVES_UP_AT = 12.0  # tiles from home
LEADER_GIVES_UP_AT = 18.0  # the leader and his helpers fight up to the shore
NOTICES_PAIN = 0.35  # seconds from the first wound until it turns to fight


class Boar(Charger):
    def __init__(self, world: World, unit: Unit) -> None:
        super().__init__(world, unit)
        self.aims_at: str | None = None  # the player for whom it scrapes the ground
        self.next_stroll_at = 0.0
        self.is_angry = False
        self.has_backed_off = False  # since the last charge
        self.leader: Unit | None = None  # whom it helps to fight

    def think(self, now: float) -> None:
        if not self.unit.is_alive:
            return
        if self.notice_push(now):
            self.aims_at = None
        if self.charge:
            self.run(now)
            return
        if self.leader and not (self.leader.is_alive and self.leader.hit_by):
            self._stop_helping()
        if self.is_busy(now):
            return
        target = self._choose_target()
        if target and not self.is_angry:
            self.is_angry = True
            self.busy_until = now + NOTICES_PAIN
        elif target:
            self._fight(target, now)
        elif self.is_angry:
            self._go_home(now)
        elif distance(self.unit.position, self.unit.home) > STROLL_DISTANCE:
            self.step_toward(self.unit.home, now, "walk")  # its home is in another place now
        elif now >= self.next_stroll_at:
            self.next_stroll_at = now + random.uniform(*STROLL_PAUSE)
            self.stroll(now)

    def help(self, leader: Unit) -> None:
        """Run to those who fight with the leader."""
        self.leader = leader
        self.unit.hit_by |= leader.hit_by

    def _stop_helping(self) -> None:
        """Without the leader it is not so brave any more."""
        self.leader = None
        self.aims_at = None
        self.unit.hit_by.clear()

    # --- Fighting ---

    def _choose_target(self) -> Unit | None:
        """The one it is aiming at, or the nearest of those who have hit it. It forgets whoever fell or ran away."""
        unit = self.unit
        guarded = self.leader or unit
        gives_up_at = LEADER_GIVES_UP_AT if guarded.kind == "boar_leader" else GIVES_UP_AT
        foes = {
            foe.id: foe for foe in self.world.foes_of(unit) if distance(foe.position, guarded.home) <= gives_up_at
        }
        unit.hit_by.intersection_update(foes)
        if self.aims_at not in foes:
            self.aims_at = None
        nearest = min(foes.values(), key=lambda foe: distance(foe.position, unit.position), default=None)
        return foes.get(self.aims_at, nearest)

    def _fight(self, target: Unit, now: float) -> None:
        is_inside = target.position == self.unit.position  # so near that there is no straight line to them
        end = self._way_out() if is_inside else self.end_of_charge(target.position)
        if is_inside and end and not self.aims_at and not self.has_backed_off:
            self.has_backed_off = True
            self.step_toward(end, now, "run")  # to have room; from whoever follows, it charges right there
        elif self.aims_at and end:
            self.aims_at = None
            self.start_charge(end, now)
        elif end and distance(self.unit.position, target.position) <= CHARGES_FROM:
            if now < self.arrives_at:
                return  # finishes the step first
            self.aims_at = target.id
            self.has_backed_off = False
            self.busy_until = now + SCRAPE_TIME
            self.world.scrape(self.unit, target)
        else:
            self.aims_at = None
            self.step_toward(target.position, now, "run")

    def _way_out(self) -> Tile | None:
        """The end of a charge from under somebody who stands on the same tile: where there is the most room."""
        x, y = here = self.unit.position
        ends = [self.end_of_charge((x + dx, y + dy)) for dx, dy in DIRECTION_VECTORS.values()]
        return max((end for end in ends if end), key=lambda end: distance(here, end), default=None)

    def _go_home(self, now: float) -> None:
        if self.unit.position == self.unit.home:
            self._calm_down()
        else:
            self.step_toward(self.unit.home, now, "run")

    def _calm_down(self) -> None:
        self.is_angry = False
        self.charges_made = 0

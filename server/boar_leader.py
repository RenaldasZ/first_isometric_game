"""How the leader of the boars thinks. He fights like the others, but charges three times in a row before he is dizzy.

When half of his HP is left, he calls other boars; server/herd.py sends them.
"""
from server.boar import Boar
from server.world import REST_BEFORE_HEALING, Unit, World
from shared.units import CALL_TIME, CALLS_BELOW, LEADER_HP_FOR_EACH_HELPER


class BoarLeader(Boar):
    stops_before = 1.5  # his body is longer

    def __init__(self, world: World, unit: Unit) -> None:
        super().__init__(world, unit)
        self.has_called = False  # in this fight
        self.is_calling = False  # nobody has answered yet
        self.most_foes = 1  # who have fought with him at the same time

    def think(self, now: float) -> None:
        if self.unit.hit_by:
            self.unit.next_heal_at = now + REST_BEFORE_HEALING  # his wounds do not heal before the fight ends
        super().think(now)

    def _fight(self, target: Unit, now: float) -> None:
        unit = self.unit
        if len(unit.hit_by) > self.most_foes:
            self.most_foes = len(unit.hit_by)
            self.world.strengthen(unit, LEADER_HP_FOR_EACH_HELPER * (self.most_foes - 1))
        if not self.has_called and unit.hp <= unit.stats.max_hp * CALLS_BELOW:
            self.has_called = self.is_calling = True
            self.aims_at = None
            self.busy_until = now + CALL_TIME
            self.world.call(unit)
        else:
            super()._fight(target, now)

    def _calm_down(self) -> None:
        super()._calm_down()
        self.has_called = False
        if self.most_foes > 1:
            self.most_foes = 1
            self.world.strengthen(self.unit, 0)

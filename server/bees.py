"""The bees of the hollow tree. They sting the player who has taken their wax until that player is at the stream."""
import random
from dataclasses import dataclass

from server.world import Unit, World
from shared.bees import GATHERING_TIME, STING_DAMAGE, STING_PAUSE, STING_REACH, TIRED_AFTER, Swarm, is_saved_by_water
from shared.quests import wax_time
from shared.units import distance


@dataclass
class Chase:
    thief: Unit
    swarm: Swarm
    seen_at: float  # when the swarm was moved the last time
    stings_at: float = 0.0


class Bees:
    """Every thief has their own swarm."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.chases: list[Chase] = []

    def think(self, now: float) -> None:
        for thief in self.world.wax_thieves:
            self.chases.append(Chase(thief, Swarm(wax_time(thief.weapon) + GATHERING_TIME), now))
        self.world.wax_thieves = []
        for chase in list(self.chases):
            self._follow(chase, now)
        self.world.chased_by_bees = {chase.thief.id for chase in self.chases}

    def _follow(self, chase: Chase, now: float) -> None:
        thief, swarm = chase.thief, chase.swarm
        swarm.chase(thief.position, now - chase.seen_at)
        chase.seen_at = now
        has_left = self.world.units.get(thief.id) is not thief
        if has_left or not thief.is_alive or is_saved_by_water(thief.position) or swarm.age > TIRED_AFTER:
            self.chases.remove(chase)
            self.world.calm_bees(thief)
        elif swarm.is_flying and now >= chase.stings_at and distance(swarm.position, thief.position) <= STING_REACH:
            chase.stings_at = now + STING_PAUSE
            self.world.sting(thief, random.randint(*STING_DAMAGE), now)

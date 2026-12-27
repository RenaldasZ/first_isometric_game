"""The attack on the island. A cyclops comes for everyone who has finished the morning's work.

Whoever wounds him wins when he falls, no matter who strikes the last blow. For those who were late,
another cyclops comes. Everyone's victory is saved with their task.
"""
from server.enemy import SEA_TILE, Enemy, add_cyclops
from server.world import Unit, World

QUIET_TIME = 5.0  # seconds before a cyclops comes
BODY_TIME = 15.0  # how long a beaten one lies on the ground


class Invasion:
    def __init__(self, world: World) -> None:
        self.world = world
        self.enemy: Enemy | None = None  # there is never more than one
        self.comes_at: float | None = None
        self.body_goes_at: float | None = None

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just won."""
        waiting = [
            unit for unit in self.world.units.values()
            if unit.kind == "player" and unit.quest.awaits_cyclops
        ]
        if not self.enemy:
            self._wait_for_him(len(waiting), now)
        elif self.enemy.unit.is_alive:
            self.enemy.is_wanted = bool(waiting)
            self.enemy.think(now)
            if not waiting and self.enemy.unit.position == SEA_TILE:
                self._remove()
        elif self.body_goes_at is None:
            self.body_goes_at = now + BODY_TIME
            return self._reward(waiting)
        elif now >= self.body_goes_at:
            self._remove()
        return []

    def _wait_for_him(self, players: int, now: float) -> None:
        if not players:
            self.comes_at = None
        elif self.comes_at is None:
            self.comes_at = now + QUIET_TIME
        elif now >= self.comes_at:
            self.comes_at = None
            self.enemy = add_cyclops(self.world, SEA_TILE, players)

    def _reward(self, waiting: list[Unit]) -> list[Unit]:
        winners = [unit for unit in waiting if unit.id in self.enemy.unit.hit_by]
        for unit in winners:
            unit.quest = unit.quest.after_victory()
        return winners

    def _remove(self) -> None:
        self.world.remove(self.enemy.unit.id)
        self.enemy = None
        self.body_goes_at = None

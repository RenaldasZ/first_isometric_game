"""The attacks on the island. A cyclops comes out of the sea for everyone who has finished the morning's work.

Everyone sees him come: if another one is already on the island, the newcomer's own cyclops waits
until that fight is over, and one with whom nobody fights goes back into the sea at once.

Whoever has beaten the one who came for them can call more of them with the seashell, to grow stronger.
A cyclops does not touch anyone else who does not start the fight, as server/world.py explains in foes_of.
"""
from server.enemy import SEA_TILE, Enemy, add_cyclops
from server.world import Unit, World
from shared.levels import xp_for_fight

QUIET_TIME = 5.0  # seconds before a cyclops comes to a newcomer
CALLED_TIME = 4.0  # seconds from the call until he shows himself
BODY_TIME = 15.0  # how long a beaten one lies on the ground


class Invasion:
    def __init__(self, world: World) -> None:
        self.world = world
        self.enemy: Enemy | None = None  # there is never more than one
        self.callers: set[str] = set()  # who has blown into the shell since the last one came
        self.comes_at: float | None = None  # None while nobody waits for him
        self.body_goes_at: float | None = None

    def call(self, player: Unit, now: float) -> bool:
        """The player blows into the shell. The sea answers only when no cyclops is on the island."""
        if self.enemy or not self.world.blow(player, now):
            return False
        self.callers.add(player.id)
        return True

    def think(self, now: float) -> list[Unit]:
        """Returns the players who have just got their reward."""
        if not self.enemy:
            self._wait_for_him(now)
        elif self.enemy.unit.is_alive:
            self._watch_him(now)
        elif self.body_goes_at is None:
            self.body_goes_at = now + BODY_TIME
            return self._reward()
        elif now >= self.body_goes_at:
            self._remove()
        return []

    @property
    def _newcomers(self) -> set[str]:
        """Those whose story needs a cyclops."""
        return {unit.id for unit in self.world.units.values() if unit.quest.awaits_cyclops}

    def _wait_for_him(self, now: float) -> None:
        self.callers &= self.world.units.keys()
        newcomers = self._newcomers
        if not newcomers and not self.callers:
            self.comes_at = None
        elif self.comes_at is None:
            self.comes_at = now + (QUIET_TIME if newcomers else CALLED_TIME)
        elif now >= self.comes_at:
            self.enemy = add_cyclops(self.world, SEA_TILE, newcomers | self.callers)
            self.callers = set()
            self.comes_at = None

    def _watch_him(self, now: float) -> None:
        enemy, players = self.enemy, self.world.units.keys()
        late = self._newcomers - enemy.unit.came_for
        if late and enemy.is_wanted and enemy.is_far_in_the_sea:
            self.world.hunt(enemy.unit, enemy.unit.came_for | late)
            late = set()
        is_fought = bool(enemy.unit.hit_by & players)
        enemy.is_wanted = is_fought or (not late and bool(enemy.unit.came_for & players))
        enemy.think(now)
        if not enemy.is_wanted and enemy.is_gone:
            self._remove()

    def _reward(self) -> list[Unit]:
        """Everyone who has fought with him grows stronger, but only those he came for go on with their story."""
        fallen = self.enemy.unit
        winners = [unit for unit in self.world.units.values() if unit.id in fallen.lost_to]
        for unit in winners:
            if unit.id in fallen.came_for:
                unit.quest = unit.quest.after_victory()
            self.world.give_xp(unit, xp_for_fight(fallen.lost_to[unit.id], fallen.stats.max_hp))
        return winners

    def _remove(self) -> None:
        self.world.remove(self.enemy.unit.id)
        self.enemy = None
        self.body_goes_at = None

import random

from ursina import Entity, Vec3, clamp, time

from client.core.state import GameState
from client.core.unit import Unit
from client.world.cleanup import destroy_all
from client.world.forest_trees import HOLLOW
from client.world.shapes import to_3d
from client.world.sounds import sounds
from client.world.swarm import BeeCloud
from shared.bees import SPEED, Swarm, is_saved_by_water
from shared.forest import BEE_TREE, FOREST_BLOCKED, WAX_TILE
from shared.quests import Quest
from shared.units import distance
from shared.world import GRID_HEIGHT, GRID_WIDTH, Tile

NEAR = 1.6  # tiles: from here the player steps to the hollow without being told exactly where
AT_HOME, AT_HOME_SPREAD = 0.09, 0.30  # a few bees always fly around the hollow
ANGRY_SPREAD = 0.62  # tiles
SWARM_HEIGHT = 1.25  # tiles: around the head and the shoulders
TRAIL = 0.22  # seconds: so late are the last bees
GOES_HOME_FOR = 2.5  # seconds until those who have lost the player cannot be seen any more
TREE_HEARD, SWARM_HEARD = 6.0, 14.0  # tiles
HUM = 0.22  # how loud the tree is; 1 = the swarm around the head
BUZZ_PAUSE = (0.7, 1.6)  # seconds between single bees that fly right past the ear
BANKS = [
    (x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if (x, y) not in FOREST_BLOCKED and is_saved_by_water((x, y))
]


class FlyingSwarm:
    """The bees that chase one player, and then fly home."""

    def __init__(self, parent: Entity, swarm: Swarm) -> None:
        self.swarm = swarm
        self.cloud = BeeCloud(parent, _hollow(), 0.0, AT_HOME_SPREAD)
        self.trail = Vec3(0, 0, 0)
        self.home_for = 0.0  # seconds since they gave up
        self.next_buzz_in = 0.0

    @property
    def is_gone(self) -> bool:
        return self.home_for >= GOES_HOME_FOR

    def chase(self, thief: Unit) -> None:
        self.swarm.chase(thief.position, time.dt)
        comes_out = clamp(self.swarm.age / self.swarm.leaves_in, 0, 1)
        self.cloud.strength = comes_out ** 2
        self.cloud.spread = AT_HOME_SPREAD + (ANGRY_SPREAD - AT_HOME_SPREAD) * comes_out
        if self.swarm.is_flying:
            self._fly_to(to_3d(*self.swarm.position, height=SWARM_HEIGHT), SPEED * 1.6)
            self.next_buzz_in -= time.dt
            if self.next_buzz_in <= 0:
                self.next_buzz_in = random.uniform(*BUZZ_PAUSE)
                sounds.play("bee", self.cloud.position, loudness=random.uniform(0.5, 1.0))
        else:
            self.cloud.show_bees(self.trail)

    def go_home(self) -> None:
        self.home_for += time.dt
        self.cloud.strength = min(self.cloud.strength, 1 - self.home_for / GOES_HOME_FOR)
        self._fly_to(_hollow() + Vec3(0, 1, 0), SPEED * 0.5)

    def _fly_to(self, goal: Vec3, speed: float) -> None:
        before = Vec3(*self.cloud.position)
        way = goal - before
        most = speed * time.dt
        self.cloud.position = goal if way.length() <= most else before + way.normalized() * most
        late = (before - self.cloud.position) * (TRAIL / time.dt) if time.dt else Vec3(0, 0, 0)
        self.trail += (late - self.trail) * min(time.dt * 6, 1)
        self.cloud.show_bees(self.trail)


class BeeWork(Entity):
    """The bees of the hollow tree, and the wax that the player goes to take."""

    def __init__(self) -> None:
        super().__init__()
        self.is_awaited = False  # the player clicked the tree: walk there and take the wax
        BeeCloud(self, _hollow(), AT_HOME, AT_HOME_SPREAD)
        self.swarms: dict[str, FlyingSwarm] = {}

    def refresh(self, state: GameState, ear: Vec3) -> None:
        """ear: the place that the camera looks at."""
        if not state.quest.seeks_wax:
            self.is_awaited = False
        for thief_id, swarm in state.swarms.items():
            flying = self.swarms.get(thief_id)
            if not flying or flying.swarm is not swarm:
                self._remove(thief_id)
                self.swarms[thief_id] = FlyingSwarm(self, swarm)
        loudest = HUM * _nearness(ear, _hollow(), TREE_HEARD)
        for thief_id, flying in list(self.swarms.items()):
            if thief_id in state.swarms and thief_id in state.units:
                flying.chase(state.units[thief_id])
            else:
                flying.go_home()
            loudest = max(loudest, flying.cloud.strength * _nearness(ear, flying.cloud.position, SWARM_HEARD))
            if flying.is_gone:
                self._remove(thief_id)
        sounds.keep_playing("bees", loudest)

    def _remove(self, thief_id: str) -> None:
        if thief_id in self.swarms:
            destroy_all(self.swarms.pop(thief_id).cloud)

    # --- What the player can take ---

    @staticmethod
    def is_near(player: Unit, quest: Quest) -> bool:
        return quest.seeks_wax and distance(player.tile, WAX_TILE) <= NEAR

    @staticmethod
    def is_at(tile: Tile | None, quest: Quest) -> bool:
        """For the mouse."""
        return quest.seeks_wax and tile in (BEE_TREE, WAX_TILE)

    def is_ready_to_take(self, player: Unit) -> bool:
        return self.is_awaited and player.tile == WAX_TILE

    @staticmethod
    def nearest_bank(player: Unit) -> Tile:
        return min(BANKS, key=lambda tile: distance(tile, player.tile))


def _hollow() -> Vec3:
    return to_3d(*BEE_TREE) + HOLLOW


def _nearness(ear: Vec3, place: Vec3, heard: float) -> float:
    return max(1 - distance((ear.x, ear.z), (place.x, place.z)) / heard, 0) ** 1.5

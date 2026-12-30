"""Everyone who can walk and fight, and how strong they are. Change the numbers here to balance the game."""
from dataclasses import dataclass, replace
from math import hypot
from typing import Literal

from shared.levels import DAMAGE_PER_LEVEL, HP_PER_LEVEL
from shared.profile import Keepsake, Profile
from shared.world import Tile

Kind = Literal["player", "cyclops", "boar", "boar_leader", "wolf", "lycaon", "aithra", "heracles", "icarus", "sheep", "polyphemus", "minos", "ariadne", "daedalus", "theseus", "amphitrite", "poseidon", "bull", "minotaur"]
Gait = Literal["walk", "trot", "run"]
Weapon = Literal["pitchfork", "trident", "axe", "swords"]  # of players
PEACEFUL: frozenset[Kind] = frozenset({"sheep", "bull", "minotaur"})  # nobody can hurt them
SOLID: frozenset[Kind] = frozenset({"sheep", "polyphemus", "bull", "minotaur"})  # nobody can walk through them


@dataclass(frozen=True)
class Stats:
    max_hp: int
    speed: float  # tiles per second
    damage: tuple[int, int]  # weakest and strongest hit
    reach: float  # tiles
    attack_pause: float  # seconds from the start of one attack to the next
    strike_delay: float  # seconds from the start of an attack until it hits
    healing: int = 5  # HP per second while resting


STATS: dict[Kind, Stats] = {
    "player": Stats(
        max_hp=100, speed=4.0, damage=(12, 18), reach=2.0, attack_pause=0.8, strike_delay=0.25
    ),
    "cyclops": Stats(
        max_hp=360, speed=2.4, damage=(16, 24), reach=1.5, attack_pause=1.9, strike_delay=0.65
    ),
    # A boar has no usual attack: it charges, see server/boar.py.
    "boar": Stats(
        max_hp=64, speed=0.9, damage=(14, 20), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # The old one that leads the others, see server/boar_leader.py.
    "boar_leader": Stats(
        max_hp=700, speed=0.9, damage=(22, 30), reach=1.5, attack_pause=1.0, strike_delay=0.5
    ),
    # It leaps, see server/pack.py, and whoever is near gets bitten.
    "wolf": Stats(
        max_hp=110, speed=0.95, damage=(15, 21), reach=1.5, attack_pause=1.2, strike_delay=0.5
    ),
    # The leader of the wolves, see server/lycaon.py.
    "lycaon": Stats(
        max_hp=850, speed=0.95, damage=(18, 25), reach=2.0, attack_pause=1.2, strike_delay=0.5
    ),
    # She does not fight.
    "aithra": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # He teaches, but nobody fights with him.
    "heracles": Stats(
        max_hp=1000, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # He only sits and talks.
    "icarus": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # The king of Crete does not fight himself.
    "minos": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # His daughter waits in the yard with the bulls.
    "ariadne": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # The father of Icarus works behind the grate of the labyrinth.
    "daedalus": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # The older brother of the players sits wounded in the labyrinth.
    "theseus": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # The queen of the sea and her husband only talk. He walks slowly.
    "amphitrite": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    "poseidon": Stats(
        max_hp=100, speed=1.6, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # It only grazes, see server/flock.py.
    "sheep": Stats(
        max_hp=100, speed=0.65, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # People leap over it, see server/bull.py. It throws those who fail to the side.
    "bull": Stats(
        max_hp=1000, speed=1.1, damage=(8, 12), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # No weapon hurts him, see server/minotaur.py. He throws those who do not leap over him to the side.
    "minotaur": Stats(
        max_hp=900, speed=1.7, damage=(28, 38), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
    # He comes home with his sheep, see server/homecoming.py. His blows are in shared/polyphemus.py.
    "polyphemus": Stats(
        max_hp=1400, speed=2.0, damage=(30, 40), reach=2.0, attack_pause=1.0, strike_delay=0.5
    ),
}

# The cyclops and Lycaon also strike the ground. It hurts everyone around them, but there is time to run away.
SLAM_REACH = 2.6  # tiles
SLAM_DELAY = 1.3  # seconds from the start until it hits
SLAM_DAMAGE = (32, 42)
ROAR_TIME = 1.8  # seconds
HP_FOR_EACH_HELPER = 300  # he is stronger when he comes for several players at once
RAGE_BELOW = 0.5  # share of HP
RAGE_PAUSE = 0.7  # an angry cyclops waits only this part of the usual pause between attacks

# An angry boar scrapes the ground, chooses a straight line, and a moment later runs along it.
SCRAPE_TIME = 0.6  # seconds until it chooses the line


@dataclass(frozen=True)
class Charging:
    half_width: float  # tiles from the line in which a charge hurts; one step straight aside is enough
    in_a_row: int  # after this many charges it is dizzy, if the last one was a miss
    dizzy_time: float  # seconds
    speed: float = 7.0  # tiles per second
    warning: float = 0.8  # seconds from choosing the line until it runs
    runs_past: float = 3.0  # tiles behind the player, if it misses
    shortest: float = 4.0  # tiles


CHARGING: dict[Kind, Charging] = {
    "boar": Charging(half_width=0.6, in_a_row=1, dizzy_time=2.0),
    "boar_leader": Charging(half_width=0.85, in_a_row=3, dizzy_time=3.2),
    "wolf": Charging(half_width=0.55, in_a_row=1, dizzy_time=1.3, speed=8.0, warning=0.5, runs_past=1.5, shortest=2.5),
    "bull": Charging(half_width=0.8, in_a_row=1, dizzy_time=0.0, speed=5.6, warning=0.9, runs_past=4.5, shortest=9.0),
    "minotaur": Charging(half_width=0.8, in_a_row=1, dizzy_time=3.2, speed=6.4, warning=0.9),
    "lycaon": Charging(half_width=0.7, in_a_row=2, dizzy_time=2.6, speed=8.5, warning=0.8, runs_past=1.5, shortest=3.5),
}

# How fast animals move, in tiles per second. Other units always move at the speed from STATS.
_BOAR_GAITS: dict[Gait, float] = {"walk": STATS["boar"].speed, "run": 3.4}
_WOLF_GAITS: dict[Gait, float] = {"walk": STATS["wolf"].speed, "trot": 2.6, "run": 4.8}
GAITS: dict[Kind, dict[Gait, float]] = {
    "boar": _BOAR_GAITS,
    "boar_leader": _BOAR_GAITS,
    "wolf": _WOLF_GAITS,
    "lycaon": _WOLF_GAITS,
    "bull": {"walk": STATS["bull"].speed, "run": 3.4},
    "minotaur": {"walk": STATS["minotaur"].speed, "run": 3.2},
    "sheep": {"walk": STATS["sheep"].speed, "trot": 1.25},  # quick steps, when they are driven home
}

# What only the leader does.
CALLS_BELOW = 0.5  # share of HP; then he calls other boars to help
CALL_TIME = 1.9  # seconds
LEADER_HP_FOR_EACH_HELPER = 400  # he becomes stronger at once when one more player attacks him
LYCAON_HP_FOR_EACH_HELPER = 450  # and Lycaon too

# How each thing from the basket changes a player.
KEEPSAKE_BONUSES: dict[Keepsake, dict[str, float]] = {
    "shell": {"healing": 8},
    "anchor": {"max_hp": 120},
    "feather": {"speed": 4.5},
}

# How each weapon changes a player. The numbers in STATS are for the pitchfork.
WEAPON_BONUSES: dict[Weapon, dict] = {
    "pitchfork": {},
    "trident": {"damage": (16, 22), "reach": 2.9},
    # Slow, but every blow is heavy. It is a long way from over the shoulder, so there is time to step aside.
    "axe": {"damage": (40, 56), "attack_pause": 1.5, "strike_delay": 0.55},
    # Weak blows, but there are many of them. One has to come close.
    "swords": {"damage": (8, 14), "reach": 1.5, "attack_pause": 0.45, "strike_delay": 0.2},
}
# What lies under the heavy stone.
GIFTS: dict[Keepsake, Weapon] = {"shell": "trident", "anchor": "axe", "feather": "swords"}


def stats_of(
    kind: Kind, profile: Profile | None, level: int = 1, weapon: Weapon | None = None
) -> Stats:
    bonus = KEEPSAKE_BONUSES[profile.keepsake] if profile else {}
    stats = replace(STATS[kind], **bonus, **WEAPON_BONUSES[weapon or "pitchfork"] if kind == "player" else {})
    weakest, strongest = stats.damage
    more = DAMAGE_PER_LEVEL * (level - 1)
    return replace(
        stats, max_hp=stats.max_hp + HP_PER_LEVEL * (level - 1), damage=(weakest + more, strongest + more)
    )


def is_enraged(kind: Kind, hp: int, max_hp: int) -> bool:
    return kind == "cyclops" and 0 < hp <= max_hp * RAGE_BELOW


# How far the wave throws them, compared with a light enemy. Nobody can move Polyphemus.
PUSHED: dict[Kind, float] = {"boar": 1.0, "wolf": 1.0, "boar_leader": 0.6, "lycaon": 0.6, "cyclops": 0.4}
KNOCK_TIME = 1.5  # seconds before they can do anything again


def distance(a: Tile, b: Tile) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])


def in_reach(stats: Stats, attacker: Tile, target: Tile) -> bool:
    return distance(attacker, target) <= stats.reach

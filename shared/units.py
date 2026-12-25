"""Everyone who can walk and fight, and how strong they are. Change the numbers here to balance the game."""
from dataclasses import dataclass, replace
from math import hypot
from typing import Literal

from shared.profile import Keepsake, Profile
from shared.world import Tile

Kind = Literal["player", "cyclops", "aithra"]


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
        max_hp=120, speed=2.4, damage=(10, 16), reach=1.5, attack_pause=1.9, strike_delay=0.65
    ),
    # She does not fight.
    "aithra": Stats(
        max_hp=100, speed=2.4, damage=(0, 0), reach=1.0, attack_pause=1.0, strike_delay=0.5
    ),
}

# How each thing from the basket changes a player.
KEEPSAKE_BONUSES: dict[Keepsake, dict[str, float]] = {
    "shell": {"healing": 8},
    "anchor": {"max_hp": 120},
    "feather": {"speed": 4.5},
}


def stats_of(kind: Kind, profile: Profile | None) -> Stats:
    bonus = KEEPSAKE_BONUSES[profile.keepsake] if profile else {}
    return replace(STATS[kind], **bonus)


def distance(a: Tile, b: Tile) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])


def in_reach(kind: Kind, attacker: Tile, target: Tile) -> bool:
    return distance(attacker, target) <= STATS[kind].reach

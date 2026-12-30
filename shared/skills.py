"""The two strong blows of every weapon, which Heracles teaches, and the wave, a gift of Poseidon.

Change the numbers here to balance the game.

A skill hurts every enemy in its area, and then the player has to wait before using it again.
"""
from dataclasses import dataclass
from math import cos, hypot, radians

from shared.units import Weapon

Way = tuple[float, float]  # a direction on the map, of any length


@dataclass(frozen=True)
class Skill:
    name: str
    strength: float  # how many times stronger every hit is than a usual blow
    hits_at: tuple[float, ...]  # seconds from the start; some skills hit more than once
    time: float  # seconds until the player can walk and fight again
    pause: float  # seconds from the start until the same skill can be used again
    reach: float  # tiles
    half_angle: float = 180  # degrees to each side of the way; 180 = everyone around
    half_width: float | None = None  # tiles; if it is given, the area is a straight strip and not a part of a circle
    ahead: float = 0.0  # tiles from the player to the middle of the circle
    push: float = 0.0  # tiles that a light enemy is thrown back, see PUSHED in shared/units.py

    def can_hit(self, attacker: Way, way: Way, target: Way) -> bool:
        length = hypot(*way)
        forward = (way[0] / length, way[1] / length)
        x = target[0] - attacker[0] - forward[0] * self.ahead
        y = target[1] - attacker[1] - forward[1] * self.ahead
        far, along = hypot(x, y), x * forward[0] + y * forward[1]
        if self.half_width is not None:
            return 0 <= along <= self.reach and abs(x * forward[1] - y * forward[0]) <= self.half_width
        return far <= self.reach and (far < 0.01 or along >= far * cos(radians(self.half_angle)) - 0.001)


# The first one is on the key Q, the second one on R.
SKILLS: dict[Weapon, tuple[Skill, Skill]] = {
    "trident": (
        Skill("Gilus dūris", 2.2, hits_at=(11 / 24,), time=0.95, pause=5, reach=3.9, half_width=0.7),
        Skill("Šienapjūtė", 1.5, hits_at=(14 / 24,), time=1.15, pause=8, reach=3.0, half_angle=110),
    ),
    "axe": (
        Skill("Platus kirtis", 1.1, hits_at=(17 / 24,), time=1.35, pause=6, reach=2.6, half_angle=105),
        Skill("Žemės skėlimas", 1.9, hits_at=(22 / 24,), time=1.55, pause=10, reach=2.0, ahead=1.3),
    ),
    "swords": (
        Skill("Žirklės", 1.5, hits_at=(9 / 24, 17 / 24), time=1.05, pause=4, reach=1.9, half_angle=65),
        Skill("Viesulas", 1.7, hits_at=(11 / 24, 18 / 24), time=1.15, pause=8, reach=2.0),
    ),
}
# Sea water rises around the player and throws everybody back. The same with every weapon, on the key T.
WAVE = Skill("Banga", 0.8, hits_at=(20 / 24,), time=1.45, pause=20, reach=4.2, push=3.2)
WAVE_SLOT = 2


def skill_of(weapon: Weapon | None, slot: int) -> Skill | None:
    """slot: 0, 1 or WAVE_SLOT. Nobody can do much with a pitchfork."""
    return (*SKILLS[weapon], WAVE)[slot] if weapon in SKILLS else None

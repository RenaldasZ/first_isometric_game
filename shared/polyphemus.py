"""How strong Polyphemus is in the fight: the two blows of his club, the rocks that he throws when he is wounded,
and the smoke of the fire, in which he sees nothing and only listens.

All of it is slow, and the ground shows in red where it will hurt.

Their areas are described the same way as the strong blows of players, see shared/skills.py. Change the numbers here
to balance the fight. The movements are in tools/polyphemus_moves.py.
"""
from collections.abc import Collection
from math import hypot

from shared.cave import PILLARS
from shared.skills import Skill, Way

POUND, SWEEP, THROW = 0, 1, 2
GIANT_BLOWS: tuple[Skill, Skill] = (
    Skill("pound", 1.2, hits_at=(31 / 24,), time=2.45, pause=0, reach=1.7, ahead=2.3),  # the ground in front of him
    Skill("sweep", 0.9, hits_at=(30 / 24,), time=2.45, pause=0, reach=3.4, half_angle=100),  # everybody who is not behind him
)
# A rock hurts everybody near the place where it falls. If there is a pillar on its way, only the pillar breaks.
ROCK = Skill("throw", 1.3, hits_at=(47 / 24,), time=2.9, pause=0, reach=2.2)  # here it leaves his hand and does not hurt yet
GIANT_SKILLS = (*GIANT_BLOWS, ROCK)
THROWS_BELOW = 2 / 3  # share of his HP: then he goes away from the players and throws
BLIND_BELOW = 1 / 3  # then he strikes the fire, and the smoke stings his only eye
ROCK_TAKEN = 17 / 24  # seconds from the start: it is in his hand
AIMS_AFTER = 1.2  # seconds from the start; from now on the place where it will fall does not change
ROCK_SPEED = 12.0  # tiles per second
PILLAR_STOPS = 1.0  # tiles from its middle to the way of the rock
RUBS_EYE = 3.3  # seconds after that blow; then he begins to listen
DEAF_AFTER = 0.45  # seconds after a blow lands. Until then its noise covers all steps
GIANT_HP_FOR_EACH_HELPER = 700  # he is stronger when more players fight with him


def middle_of_pillar(pillar: int) -> Way:
    """On the map, where whole numbers are the middles of tiles."""
    x, y, width, height = PILLARS[pillar]
    return x + (width - 1) / 2, y + (height - 1) / 2


def pillar_on_way(start: Way, end: Way, broken: Collection[int]) -> int | None:
    """The first standing pillar that a rock would hit before it falls."""
    way = (end[0] - start[0], end[1] - start[1])
    length = hypot(*way)
    hit: list[tuple[float, int]] = []
    for pillar in set(range(len(PILLARS))).difference(broken):
        x, y = (a - b for a, b in zip(middle_of_pillar(pillar), start))
        along, aside = (x * way[0] + y * way[1]) / length, (x * way[1] - y * way[0]) / length
        if 0 < along < length and abs(aside) <= PILLAR_STOPS:
            hit.append((along, pillar))
    return min(hit)[1] if hit else None

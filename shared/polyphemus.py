"""The two blows of Polyphemus with his club. Both are slow, and the ground shows in red where they will hurt.

Their areas are described the same way as the strong blows of players, see shared/skills.py. Change the numbers here
to balance the fight. The movements are in tools/polyphemus_moves.py.
"""
from shared.skills import Skill

POUND, SWEEP = 0, 1
GIANT_BLOWS: tuple[Skill, Skill] = (
    Skill("pound", 1.2, hits_at=(31 / 24,), time=2.45, pause=0, reach=1.7, ahead=2.3),  # the ground in front of him
    Skill("sweep", 0.9, hits_at=(30 / 24,), time=2.45, pause=0, reach=3.4, half_angle=100),  # everybody who is not behind him
)
GIANT_HP_FOR_EACH_HELPER = 700  # he is stronger when more players fight with him

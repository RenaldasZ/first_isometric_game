"""Experience and levels. Work and won fights make a player stronger. Change the numbers here to balance the game."""
MAX_LEVEL = 10
FIRST_STEP = 100  # experience from level 1 to 2; every next step is longer by the same amount

VEGETABLE_XP = 10  # for each one
PILE_XP = 10  # for each gathered pile of hay
CYCLOPS_XP = 200  # for everyone who has really fought with him, however many they are
FEATHER_XP = 20  # for each one
WAX_XP = 40
LEAP_XP = 60  # for each leap over the bull, while Ariadne teaches
BOAR_XP = 30  # the same for a wild boar
LEADER_XP = 250  # and for the leader of the boars
WOLF_XP = 45  # and for a wolf
LYCAON_XP = 350  # and for the leader of the wolves
POLYPHEMUS_XP = 450
ASTERIUS_XP = 600
FAIR_SHARE = 0.1  # of its HP; whoever took away less than this gets a smaller part of the experience

HP_PER_LEVEL = 12
DAMAGE_PER_LEVEL = 2


def xp_for(level: int) -> int:
    """All the experience needed to reach this level: 0, 100, 300, 600, 1000..."""
    return FIRST_STEP * level * (level - 1) // 2


def xp_for_fight(damage: int, max_hp: int, reward: int = CYCLOPS_XP) -> int:
    """What a player gets who took away this many of the enemy's HP."""
    part = damage / (max_hp * FAIR_SHARE)
    return max(1, round(reward * min(part, 1)))


def level_of(xp: int) -> int:
    level = 1
    while level < MAX_LEVEL and xp >= xp_for(level + 1):
        level += 1
    return level


def level_progress(xp: int) -> tuple[int, int]:
    """(experience gained since the last level, experience from it to the next one). (0, 0) at the highest level."""
    level = level_of(xp)
    if level == MAX_LEVEL:
        return 0, 0
    return xp - xp_for(level), xp_for(level + 1) - xp_for(level)

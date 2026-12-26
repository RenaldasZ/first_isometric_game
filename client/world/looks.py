"""What everyone looks like: colors, clothes, weapon and size."""
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from ursina import Entity

from client.config import HERO_MODEL, HEROINE_MODEL
from client.world.weapons import make_club, make_pitchfork, make_trident
from shared.profile import Cloth, Gender, HairColor, HairStyle, Profile, Skin
from shared.units import Kind


@dataclass(frozen=True)
class Look:
    """What one kind of unit looks like. Colors are red, green and blue amounts of light."""

    scale: float
    skin: tuple[float, float, float]
    cloth: tuple[float, float, float]
    trim: tuple[float, float, float]
    hair: tuple[float, float, float]
    make_weapon: Callable[[Entity], Entity] | None
    attack: str  # name of the animation in the model
    attack_hits_at: float  # seconds into that animation
    wears: tuple[str, ...]  # which parts of the model, see tools/hero_outfit.py
    # For a weapon in one hand, how it is tilted: 0 = upright, 90 = pointing forward. Each pair is
    # (time, tilt), where time 1 is the moment of the hit. Empty = a long shaft for both hands.
    tilts: tuple[tuple[float, float], ...] = ()
    # The same for a blow to the ground, and for a roar, where time is in seconds. Only a cyclops has them.
    slam_tilts: tuple[tuple[float, float], ...] = ()
    roar_tilts: tuple[tuple[float, float], ...] = ()
    angry_skin: tuple[float, float, float] | None = None
    trim_shine: float = 0.04
    mantle: tuple[float, float, float] | None = None  # cape and shawl; None = the same as cloth
    width: float = 1.0  # less than 1 = slimmer
    has_one_eye: bool = False
    model: Path = HERO_MODEL
    height: float = 1.75  # of the model, in map tiles, before it is scaled
    # Degrees. While raking, the pitchfork points a little to the side, so turn to have the hay in front of it.
    rake_turn: float = 0
    rake_slide: float = 0.30  # tiles; how much farther than FORK_LENGTH the right hand is from the prongs


# Clothes and hair. A model does not need to have all of them.
ALL_PARTS = {
    "hair", "short_hair", "beard", "tunic", "skirt", "belt", "cape", "pins", "robe", "sleeves", "hood",
}

Color = tuple[float, float, float]

# What a player can choose. The names come from shared/profile.py.
MODELS: dict[Gender, tuple[Path, float]] = {"male": (HERO_MODEL, 1.75), "female": (HEROINE_MODEL, 1.65)}  # and heights
# The end of the shaft passes him on the right and her on the left. See tools/hero_work.py.
RAKE_TURNS: dict[Gender, float] = {"male": 0, "female": -22}
RAKE_SLIDES: dict[Gender, float] = {"male": 0.30, "female": 0}
HAIR_PARTS: dict[HairStyle, str] = {"short": "short_hair", "long": "hair"}
HAIR_COLORS: dict[HairColor, Color] = {
    "brown": (0.20, 0.105, 0.05),
    "black": (0.03, 0.025, 0.022),
    "blond": (0.55, 0.36, 0.14),
    "red": (0.36, 0.10, 0.03),
}
SKIN_COLORS: dict[Skin, Color] = {
    "fair": (0.70, 0.42, 0.28),
    "tanned": (0.56, 0.27, 0.145),
    "brown": (0.33, 0.15, 0.075),
    "dark": (0.13, 0.058, 0.032),
}
CLOTH_COLORS: dict[Cloth, Color] = {
    "wool": (0.31, 0.25, 0.165),
    "blue": (0.05, 0.12, 0.24),
    "green": (0.10, 0.17, 0.06),
    "red": (0.28, 0.05, 0.03),
    "ochre": (0.42, 0.23, 0.05),
}

LOOKS: dict[Kind, Look] = {
    "player": Look(
        # A young villager: undyed wool, leather belt, a pitchfork from the barn.
        scale=1.0, skin=(0.56, 0.27, 0.145), cloth=(0.31, 0.25, 0.165), trim=(0.13, 0.060, 0.026),
        hair=(0.20, 0.105, 0.05), wears=("short_hair", "tunic", "skirt", "belt"),
        make_weapon=make_pitchfork, attack="stab", attack_hits_at=8 / 24,
    ),
    "cyclops": Look(
        scale=1.6, skin=(0.30, 0.29, 0.17), cloth=(0.10, 0.05, 0.025), trim=(0.20, 0.13, 0.06),
        hair=(0.10, 0.07, 0.05), wears=("skirt", "belt"),
        make_weapon=make_club, attack="smash", attack_hits_at=18 / 24,
        tilts=((0, 125), (0.55, -35), (0.8, -35), (1, 105), (1.3, 110), (1.9, 125)),
        slam_tilts=((0, 125), (0.23, 30), (0.48, -50), (0.84, -50), (1, 125), (1.26, 125), (1.65, 125)),
        roar_tilts=((0, 125), (0.33, 110), (0.58, 80), (1.37, 80), (1.75, 125)),
        angry_skin=(0.42, 0.15, 0.085), has_one_eye=True,
    ),
    "aithra": Look(
        # Once a princess, now a woman of the island: plain linen, a warm shawl, gray hair.
        scale=0.95, width=0.86, skin=(0.62, 0.35, 0.22), cloth=(0.36, 0.31, 0.23),
        trim=(0.16, 0.035, 0.03), hair=(0.30, 0.27, 0.24), mantle=(0.20, 0.055, 0.05),
        wears=("short_hair", "robe", "sleeves", "hood"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
}

# The hero's father. He is not in the game yet: his look waits here for his part of the story.
POSEIDON_LOOK = Look(
    scale=1.15, skin=(0.56, 0.27, 0.145), cloth=(0.018, 0.13, 0.22), trim=(0.75, 0.46, 0.10),
    hair=(0.42, 0.37, 0.31), wears=("hair", "beard", "skirt", "belt", "cape", "pins"), trim_shine=0.5,
    make_weapon=make_trident, attack="stab", attack_hits_at=8 / 24,
)


def look_of(kind: Kind, profile: Profile | None) -> Look:
    look = LOOKS[kind]
    if not profile:
        return look
    model, height = MODELS[profile.gender]
    return replace(
        look,
        model=model,
        height=height,
        rake_turn=RAKE_TURNS[profile.gender],
        rake_slide=RAKE_SLIDES[profile.gender],
        hair=HAIR_COLORS[profile.hair_color],
        skin=SKIN_COLORS[profile.skin],
        cloth=CLOTH_COLORS[profile.cloth],
        wears=(HAIR_PARTS[profile.hair_style], "tunic", "skirt", "belt"),
    )

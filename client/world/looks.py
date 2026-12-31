"""What everyone looks like: colors, clothes, weapon and size."""
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from ursina import Entity, Vec3

from client.config import (
    AITHRA_MODEL,
    AMPHITRITE_MODEL,
    ARIADNE_MODEL,
    DAEDALUS_MODEL,
    HERACLES_MODEL,
    HERO_MODEL,
    HEROINE_MODEL,
    ICARUS_MODEL,
    MINOS_MODEL,
    MINOTAUR_MODEL,
    POLYPHEMUS_MODEL,
    POSEIDON_MODEL,
    THESEUS_MODEL,
)
from client.world.swords import Swords
from client.world.weapons import make_axe, make_club, make_long_club, make_pitchfork, make_sea_trident, make_tree_club, make_trident
from shared.profile import Cloth, Gender, HairColor, HairStyle, Profile, Skin
from shared.units import Kind, Weapon


@dataclass(frozen=True)
class SkillLook:
    """How a strong blow from shared/skills.py is shown. The movement is made to hit exactly when the server says so."""

    animation: str  # see tools/hero_skills.py and tools/hero_wave.py
    trail: tuple[Vec3, Vec3] | None = None  # two points of the weapon that leave a trace in the air
    whirls: tuple[float, float] | None = None  # seconds: from when until when the whole body turns around once
    is_flat: bool = False  # an axe that goes sideways: its blades lie flat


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
    lunges_from: float = 2.05  # tiles; for a farther enemy the shaft slides forward through the hands
    next_attack: str | None = None  # the same blow for someone whose feet still stand apart after the last one
    whoosh_pitch: float = 1.0  # the sound of the weapon in the air; a heavy one is lower
    has_blades: bool = False  # an axe: it is carried on the shoulder, and a blade must go first
    armed_idle: str = "idle_armed"  # names of the animations while holding the weapon
    armed_run: str = "run_armed"
    armed_walk: str = "walk"
    comes_unarmed: bool = False  # and takes the weapon later, see Character.holds_weapon
    lift: str = "lift"  # while the weapon comes from under the stone
    blow: str = "blow"  # into the seashell
    gather: str = "gather"  # a feather from the ground
    wax: str = "wax"  # from a hollow tree
    has_two: bool = False  # swords, see swords.py
    second_attack: str | None = None  # every other time, with the other hand
    skills: tuple[SkillLook, ...] = ()
    is_held_firmly: bool = False  # a club: it moves as one with the hand
    has_club: bool = False  # the blows that only a cyclops knows
    falls_in: float = 1.5  # seconds; someone big falls slower
    angry_skin: tuple[float, float, float] | None = None
    trim_shine: float = 0.04
    mantle: tuple[float, float, float] | None = None  # cape and veil; None = the same as cloth
    eyes: tuple[float, float, float] = (0.24, 0.115, 0.042)  # the lightest part of the iris
    has_one_eye: bool = False
    has_heavy_steps: bool = False
    has_rough_skin: bool = False  # wrinkles and warts of a cyclops
    model: Path = HERO_MODEL
    height: float = 1.75  # of the model, in map tiles, before it is scaled
    seen_height: float | None = None  # of someone who sits
    # Degrees. While raking, the pitchfork points a little to the side, so turn to have the hay in front of it.
    rake_turn: float = 0
    rake_slide: float = 0.30  # tiles; how much farther than FORK_LENGTH the right hand is from the prongs


# Heads, clothes and hair. A model does not need to have all of them.
ALL_PARTS = {
    "plain_head", "head", "face", "hair", "short_hair", "beard", "tunic", "skirt", "belt", "cape", "pins", "veil",
    "lion", "broken_rod", "new_feathers", "closed_eye", "ring", "thread", "bull_head", "mane", "tail",
    "wings", "apron", "tools",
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

# How a player with each weapon looks different from LOOKS.
WEAPON_LOOKS: dict[Weapon, dict] = {
    "pitchfork": {"next_attack": "stab_again"},
    "trident": {
        "make_weapon": make_trident, "next_attack": "stab_again",
        "skills": (
            SkillLook("thrust", (Vec3(-0.13, 1.15, 0), Vec3(0.13, 1.15, 0))),
            SkillLook("sweep", (Vec3(0, 0.85, 0), Vec3(0, 1.30, 0))),
            SkillLook("call"),
        ),
    },
    "axe": {
        "make_weapon": make_axe, "attack": "chop", "attack_hits_at": 15.6 / 24,
        "whoosh_pitch": 0.72, "has_blades": True, "armed_idle": "idle_axe", "armed_run": "run_axe",
        "skills": (
            SkillLook("axe_swing", (Vec3(0, 0.25, 0), Vec3(0, 0.66, 0)), is_flat=True),
            SkillLook("axe_split", (Vec3(0, 0.25, 0), Vec3(0, 0.66, 0))),
            SkillLook("call_axe"),
        ),
    },
    "swords": {
        "make_weapon": Swords, "attack": "cut_right", "second_attack": "cut_left", "attack_hits_at": 10 / 24,
        "whoosh_pitch": 1.35, "has_two": True, "armed_idle": "idle_swords",
        "armed_run": "run_swords", "lift": "lift_swords", "blow": "blow_swords", "gather": "gather_swords", "wax": "wax_swords",
        "skills": (
            SkillLook("scissors", (Vec3(0, 0.22, 0), Vec3(0, 0.62, 0))),
            SkillLook("whirl", (Vec3(0, 0.22, 0), Vec3(0, 0.62, 0)), whirls=(7 / 24, 21 / 24)),
            SkillLook("call_swords"),
        ),
    },
}

# Seconds after a blow lands until the legs may run again.
AFTER_BLOW: dict[Weapon, float] = {"pitchfork": 0.15, "trident": 0.15, "axe": 0.3, "swords": 0.1}

LOOKS: dict[Kind, Look] = {
    "player": Look(
        # A young villager: undyed wool, leather belt, a pitchfork from the barn.
        scale=1.0, skin=(0.56, 0.27, 0.145), cloth=(0.31, 0.25, 0.165), trim=(0.13, 0.060, 0.026),
        hair=(0.20, 0.105, 0.05), wears=("head", "face", "short_hair", "tunic", "skirt", "belt"),
        make_weapon=make_pitchfork, attack="stab", attack_hits_at=8 / 24,
    ),
    "cyclops": Look(
        scale=1.6, skin=(0.30, 0.29, 0.17), cloth=(0.10, 0.05, 0.025), trim=(0.20, 0.13, 0.06),
        hair=(0.10, 0.07, 0.05), wears=("plain_head", "skirt", "belt"),
        make_weapon=make_club, attack="smash", attack_hits_at=18 / 24,
        is_held_firmly=True, has_club=True, armed_idle="idle_club", whoosh_pitch=0.6, falls_in=2.6,
        angry_skin=(0.42, 0.15, 0.085), has_one_eye=True, has_rough_skin=True,
    ),
    "aithra": Look(
        # Once a princess, now a woman of the island: a long linen dress and a dark red veil with a golden edge.
        scale=1.0, model=AITHRA_MODEL, height=1.65, skin=(0.62, 0.35, 0.22), cloth=(0.38, 0.31, 0.21),
        trim=(0.36, 0.20, 0.05), hair=(0.12, 0.062, 0.035), mantle=(0.20, 0.045, 0.045),
        wears=("face", "hair", "tunic", "skirt", "belt", "veil"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "heracles": Look(
        # The strongest of all people: a leather skirt, a club of olive wood and the skin of the Nemean lion.
        scale=1.28, model=HERACLES_MODEL, skin=(0.50, 0.235, 0.125), cloth=(0.10, 0.045, 0.020), trim=(0.22, 0.12, 0.045),
        hair=(0.055, 0.036, 0.025), wears=("face", "short_hair", "beard", "lion", "skirt", "belt"),
        make_weapon=make_long_club, attack="stab", attack_hits_at=8 / 24, is_held_firmly=True, armed_idle="idle_heracles",
    ),
    "icarus": Look(
        # He makes wings in the forest. There he sits or lies in a bush, see icarus.py.
        scale=1.0, model=ICARUS_MODEL, skin=(0.56, 0.29, 0.165), cloth=(0.31, 0.27, 0.19), trim=(0.12, 0.066, 0.034),
        hair=(0.150, 0.088, 0.044), wears=("face", "short_hair", "tunic", "wings", "broken_rod", "new_feathers", "skirt", "belt"), height=1.72, seen_height=1.0,
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "polyphemus": Look(
        # The strongest of the cyclopes. His eye is a part of the model, see polyphemus_outfit.py. He comes home with
        # empty hands: his club leans on the pillar in the cave, see client/scenes/polyphemus.py.
        scale=2.1, model=POLYPHEMUS_MODEL, skin=(0.40, 0.235, 0.145), cloth=(0.10, 0.045, 0.020), trim=(0.13, 0.066, 0.030),
        hair=(0.075, 0.056, 0.042), wears=("face", "closed_eye", "hair", "beard", "fleece", "belt"), has_rough_skin=True,
        make_weapon=make_tree_club, attack="stab", attack_hits_at=8 / 24, armed_idle="idle_giant", armed_walk="walk_club",
        has_heavy_steps=True, is_held_firmly=True, comes_unarmed=True, whoosh_pitch=0.5,
        skills=(SkillLook("pound", (Vec3(0, 0.5, 0), Vec3(0, 1, 0))), SkillLook("sweep_around", (Vec3(0, 0.5, 0), Vec3(0, 1, 0))), SkillLook("throw")),
    ),
    "minos": Look(
        # The king of Crete: a white robe, a purple cloak and a golden crown with the horns of a bull. The ring is what he throws into the sea.
        scale=1.0, model=MINOS_MODEL, skin=(0.52, 0.265, 0.15), cloth=(0.45, 0.40, 0.32), trim=(0.58, 0.35, 0.08),
        hair=(0.30, 0.28, 0.26), mantle=(0.15, 0.020, 0.085), trim_shine=0.4,
        wears=("face", "hair", "beard", "crown", "tunic", "jewels", "ring", "cape", "pins", "skirt", "belt"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "poseidon": Look(
        # The father of all players, and his eyes are like theirs. Dark hair, a wreath of golden leaves, one dark blue cloth and a trident that stands on the ground.
        scale=1.22, model=POSEIDON_MODEL, skin=(0.50, 0.245, 0.14), cloth=(0.014, 0.060, 0.135), trim=(0.58, 0.35, 0.08),
        hair=(0.036, 0.044, 0.058), trim_shine=0.4, wears=("face", "hair", "beard", "crown", "skirt", "cape", "jewels"),
        make_weapon=make_sea_trident, attack="stab", attack_hits_at=8 / 24, is_held_firmly=True, armed_idle="idle_poseidon", armed_walk="walk_poseidon",
    ),
    "amphitrite": Look(
        # His wife, the queen of the sea. A thin white chiton, a sea-green himation, pearls, and a crown with the claws of a crab.
        scale=1.06, model=AMPHITRITE_MODEL, height=1.65, skin=(0.66, 0.39, 0.26), cloth=(0.36, 0.40, 0.37), trim=(0.58, 0.35, 0.08),
        hair=(0.125, 0.045, 0.020), mantle=(0.025, 0.165, 0.165), eyes=(0.10, 0.34, 0.56), trim_shine=0.4,
        wears=("face", "hair", "tunic", "skirt", "himation", "cape", "crown", "net", "jewels"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "ariadne": Look(
        # The daughter of Minos. A skirt of flounces, black locks with golden beads, and a ball of thread at her belt.
        scale=1.0, model=ARIADNE_MODEL, height=1.65, skin=(0.62, 0.34, 0.21), cloth=(0.040, 0.085, 0.165), trim=(0.58, 0.35, 0.08),
        hair=(0.030, 0.022, 0.018), mantle=(0.48, 0.25, 0.065), trim_shine=0.4,
        wears=("face", "hair", "tunic", "jewels", "thread", "skirt", "belt"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "daedalus": Look(
        # The father of Icarus. Grey curls under a felt cap, a leather apron with chisels, and a plumb line at his belt.
        scale=1.0, model=DAEDALUS_MODEL, skin=(0.50, 0.25, 0.14), cloth=(0.27, 0.23, 0.165), trim=(0.10, 0.052, 0.026),
        hair=(0.23, 0.205, 0.18), wears=("face", "short_hair", "beard", "cap", "tunic", "apron", "tools", "skirt", "belt"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
    "theseus": Look(
        # The older brother of the players. Hair of Aithra, short in front and long behind, a torn tunic
        # with a dark red border, the sandals from under the stone, and a tied up leg.
        scale=1.0, model=THESEUS_MODEL, skin=(0.55, 0.275, 0.155), cloth=(0.33, 0.285, 0.20), trim=(0.13, 0.060, 0.026),
        hair=(0.12, 0.062, 0.035), mantle=(0.20, 0.040, 0.032), seen_height=1.0,
        wears=("face", "short_hair", "beard", "tunic", "bandage", "sandals", "skirt", "belt"),
        make_weapon=None, attack="stab", attack_hits_at=8 / 24,
    ),
}

MINOTAUR = Look(  # he is drawn by minotaur.py, because he moves like an animal
    scale=1.0, model=MINOTAUR_MODEL, skin=(0.36, 0.225, 0.15), cloth=(0.09, 0.06, 0.045), trim=(0.08, 0.045, 0.025),
    hair=(0.055, 0.036, 0.026), eyes=(0.10, 0.045, 0.02), wears=("bull_head", "mane", "tail", "skirt", "belt"),
    make_weapon=None, attack="stab", attack_hits_at=8 / 24,
)


def look_of(kind: Kind, profile: Profile | None, weapon: Weapon | None = None) -> Look:
    look = replace(LOOKS[kind], **WEAPON_LOOKS[weapon or "pitchfork"]) if kind == "player" else LOOKS[kind]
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
        wears=("head", "face", HAIR_PARTS[profile.hair_style], "tunic", "skirt", "belt"),
    )

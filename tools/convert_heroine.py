"""Make the models of the heroine, Aithra, Heracles, Icarus, Polyphemus, Minos, Ariadne, Amphitrite, Poseidon, Daedalus, Theseus, the Minotaur and the people from Athens. They are made with MPFB and walk like the hero.

MPFB is a free Blender add-on, its people may be used in any game (CC0):
https://extensions.blender.org/add-ons/mpfb/

Run from the project root (Blender 4.2 or 5.3 with MPFB):
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/heroine.glb heroine
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/aithra.glb aithra
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/heracles.glb heracles
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/icarus.glb icarus
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/polyphemus.glb polyphemus
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/minos.glb minos
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/ariadne.glb ariadne
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/amphitrite.glb amphitrite
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/poseidon.glb poseidon
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/daedalus.glb daedalus
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/theseus.glb theseus
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/minotaur.glb minotaur
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/athenian_man.glb athenian_man
    blender -b --python tools/convert_heroine.py -- Walking.fbx assets/models/athenian_woman.glb athenian_woman
"""
import sys
from math import radians
from pathlib import Path

import bpy
from bl_ext.user_default import mpfb
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from mathutils import Matrix, Quaternion, Vector

sys.path.append(str(Path(__file__).parent))
import hero_catch  # noqa: E402
import hero_leap  # noqa: E402
import hero_skills  # noqa: E402
import hero_torch  # noqa: E402
import hero_wave  # noqa: E402
from aithra_moves import make_lantern_moves  # noqa: E402
from aithra_outfit import dress_aithra  # noqa: E402
from amphitrite_moves import make_giving  # noqa: E402
from amphitrite_outfit import dress_amphitrite  # noqa: E402
from ariadne_moves import make_thread_toss  # noqa: E402
from athenian_moves import make_athenian_moves  # noqa: E402
from athenian_outfit import dress_athenian_man, dress_athenian_woman  # noqa: E402
from ariadne_outfit import dress_ariadne  # noqa: E402
from daedalus_moves import make_mason_moves  # noqa: E402
from daedalus_outfit import dress_daedalus  # noqa: E402
from export_model import export  # noqa: E402
from hero_moves import HER_SWORD_RUN, make_moves  # noqa: E402
from hero_poses import Poser  # noqa: E402
from hero_work import rake_gently  # noqa: E402
from heracles_moves import make_club_moves  # noqa: E402
from heracles_outfit import dress_heracles  # noqa: E402
from heroine_outfit import dress  # noqa: E402
from icarus_moves import make_flight, make_flying, make_sitting  # noqa: E402
from icarus_outfit import dress_icarus  # noqa: E402
from minos_moves import make_ring_throw  # noqa: E402
from minos_outfit import dress_minos  # noqa: E402
from minotaur_moves import make_minotaur_moves  # noqa: E402
from minotaur_outfit import dress_minotaur  # noqa: E402
from polyphemus_moves import make_giant_moves  # noqa: E402
from polyphemus_outfit import dress_polyphemus  # noqa: E402
from poseidon_moves import make_trident_moves  # noqa: E402
from poseidon_outfit import dress_poseidon  # noqa: E402
from theseus_moves import make_wounded_sitting  # noqa: E402
from theseus_outfit import dress_theseus  # noqa: E402

HERO_HEIGHT = 1.75  # in map tiles
FEET_CLOSER = 0.075  # MPFB makes people with their legs apart
BONE = "mixamorig:"

source, target, who = sys.argv[sys.argv.index("--") + 1:]
for item in list(bpy.data.objects):
    bpy.data.objects.remove(item)

# --- The person ---
HER_SHAPE = {
    "gender": 0.0, "age": 0.5, "muscle": 0.32, "weight": 0.12, "proportions": 1.0, "height": 0.5,
    "cupsize": 0.48, "firmness": 0.8, "race": {"asian": 0.0, "caucasian": 1.0, "african": 0.0},
}
HER_DETAILS = {  # small changes of the face and the body, from 0 to 1
    "eyes/l-eye-scale-incr": 0.5, "eyes/r-eye-scale-incr": 0.5,
    "eyes/l-eye-bag-decr": 0.6, "eyes/r-eye-bag-decr": 0.6,
    "eyes/l-eye-corner2-up": 0.3, "eyes/r-eye-corner2-up": 0.3,
    "nose/nose-scale-horiz-decr": 0.35, "nose/nose-point-width-decr": 0.35, "nose/nose-point-up": 0.3,
    "nose/nose-hump-decr": 0.4,
    "mouth/mouth-upperlip-volume-incr": 0.4, "mouth/mouth-lowerlip-volume-incr": 0.45,
    "mouth/mouth-angles-up": 0.4, "mouth/mouth-laugh-lines-in": 0.4,
    "chin/chin-width-decr": 0.4, "cheek/l-cheek-bones-incr": 0.25, "cheek/r-cheek-bones-incr": 0.25,
    "head/head-oval": 0.4, "head/head-age-decr": 0.35,
    "neck/neck-scale-horiz-decr": 0.25, "torso/measure-shoulder-dist-decr": 0.35,
    "torso/measure-hips-circ-decr": 0.8, "hip/hip-scale-horiz-decr": 0.35, "torso/measure-waist-circ-decr": 0.2,
    "stomach/stomach-tone-incr": 0.4,
}
# Aithra is old enough to be the mother of Theseus, but still slim and beautiful.
AITHRA_SHAPE = dict(HER_SHAPE, age=0.57, muscle=0.28, weight=0.18, cupsize=0.52, firmness=0.7)
AITHRA_DETAILS = HER_DETAILS | {
    "eyes/l-eye-scale-incr": 0.4, "eyes/r-eye-scale-incr": 0.4, "nose/nose-point-up": 0.1, "nose/nose-greek-incr": 0.3,
    "cheek/l-cheek-bones-incr": 0.45, "cheek/r-cheek-bones-incr": 0.45, "mouth/mouth-angles-up": 0.3,
}
HERACLES_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.70, muscle=1.0, weight=0.42, cupsize=0.5, firmness=0.5)
HERACLES_DETAILS = {
    "nose/nose-greek-incr": 0.4, "nose/nose-scale-horiz-incr": 0.2, "chin/chin-width-incr": 0.4, "chin/chin-bones-incr": 0.4,
    "eyebrows/eyebrows-trans-forward": 0.7, "eyebrows/eyebrows-trans-down": 0.4, "eyebrows/eyebrows-angle-down": 0.5, "head/head-square": 0.4,
    "eyes/l-eye-bag-decr": 0.3, "eyes/r-eye-bag-decr": 0.3, "neck/neck-scale-horiz-incr": 0.6, "neck/neck-scale-depth-incr": 0.4,
    "torso/torso-muscle-pectoral-incr": 1.0, "torso/torso-muscle-dorsi-incr": 0.8, "torso/torso-vshape-incr": 0.5,
    "torso/measure-shoulder-dist-incr": 0.4, "stomach/stomach-tone-incr": 1.0,
    "arms/l-upperarm-muscle-incr": 0.8, "arms/r-upperarm-muscle-incr": 0.8,
    "arms/l-upperarm-shoulder-muscle-incr": 0.6, "arms/r-upperarm-shoulder-muscle-incr": 0.6,
    "arms/l-lowerarm-muscle-incr": 0.8, "arms/r-lowerarm-muscle-incr": 0.8,
    "legs/l-lowerleg-muscle-incr": 0.5, "legs/r-lowerleg-muscle-incr": 0.5,
}
ICARUS_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.42, muscle=0.52, weight=0.28, cupsize=0.5, firmness=0.5)
ICARUS_DETAILS = {
    "eyes/l-eye-scale-incr": 0.45, "eyes/r-eye-scale-incr": 0.45, "eyes/l-eye-bag-decr": 0.6, "eyes/r-eye-bag-decr": 0.6,
    "nose/nose-scale-horiz-decr": 0.25, "nose/nose-greek-incr": 0.2, "nose/nose-point-width-decr": 0.3, "nose/nose-point-up": 0.2,
    "mouth/mouth-angles-up": 0.9, "mouth/mouth-lowerlip-volume-incr": 0.25, "head/head-oval": 0.35, "head/head-age-decr": 0.35,
    "cheek/l-cheek-bones-incr": 0.3, "cheek/r-cheek-bones-incr": 0.3, "chin/chin-bones-incr": 0.2, "stomach/stomach-tone-incr": 0.4,
}
# A giant: a heavy belly, thick arms and neck, big hands and feet, and a head that is small for such a body.
POLYPHEMUS_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.74, muscle=0.95, weight=0.92, cupsize=0.5, firmness=0.4)
POLYPHEMUS_DETAILS = {
    "nose/nose-scale-horiz-incr": 0.9, "nose/nose-volume-incr": 0.7, "nose/nose-hump-incr": 0.5, "nose/nose-flaring-incr": 0.6,
    "chin/chin-width-incr": 0.8, "chin/chin-bones-incr": 0.8, "chin/chin-prominent-incr": 0.4, "head/head-square": 0.7, "head/head-age-incr": 0.6,
    "cheek/l-cheek-bones-incr": 0.7, "cheek/r-cheek-bones-incr": 0.7, "mouth/mouth-scale-horiz-incr": 0.6, "mouth/mouth-angles-down": 0.4,
    "ears/l-ear-scale-incr": 0.6, "ears/r-ear-scale-incr": 0.6, "neck/neck-scale-horiz-incr": 1.0, "neck/neck-scale-depth-incr": 1.0,
    "neck/neck-scale-vert-decr": 0.5, "torso/torso-muscle-pectoral-incr": 0.8, "torso/torso-muscle-dorsi-incr": 1.0,
    "torso/torso-scale-depth-incr": 0.8, "torso/torso-scale-horiz-incr": 0.5, "torso/measure-shoulder-dist-incr": 0.9, "stomach/stomach-pregnant-incr": 0.40,
    "arms/l-upperarm-muscle-incr": 1.0, "arms/r-upperarm-muscle-incr": 1.0, "arms/l-lowerarm-muscle-incr": 1.0, "arms/r-lowerarm-muscle-incr": 1.0,
    "arms/l-upperarm-shoulder-muscle-incr": 1.0, "arms/r-upperarm-shoulder-muscle-incr": 1.0,
    "hands/l-hand-scale-incr": 1.0, "hands/r-hand-scale-incr": 1.0, "hands/l-hand-fingers-diameter-incr": 0.8, "hands/r-hand-fingers-diameter-incr": 0.8,
    "feet/l-foot-scale-incr": 0.8, "feet/r-foot-scale-incr": 0.8, "head/head-scale-vert-decr": 0.4, "head/head-scale-horiz-decr": 0.3,
    "legs/l-lowerleg-muscle-incr": 0.8, "legs/r-lowerleg-muscle-incr": 0.8, "legs/l-upperleg-muscle-incr": 0.8, "legs/r-upperleg-muscle-incr": 0.8, "legs/measure-calf-circ-incr": 0.5, "feet/measure-ankle-circ-incr": 0.5,
}
# An old king who still stands straight: thin cheeks, a high nose, heavy eyebrows, and he does not smile.
MINOS_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.92, muscle=0.55, weight=0.40, cupsize=0.5, firmness=0.5)
MINOS_DETAILS = {
    "nose/nose-greek-incr": 0.5, "nose/nose-hump-incr": 0.45, "nose/nose-scale-horiz-decr": 0.2, "nose/nose-point-width-decr": 0.2,
    "cheek/l-cheek-bones-incr": 0.6, "cheek/r-cheek-bones-incr": 0.6, "cheek/l-cheek-volume-decr": 0.5, "cheek/r-cheek-volume-decr": 0.5,
    "chin/chin-bones-incr": 0.3, "chin/chin-prominent-incr": 0.2, "mouth/mouth-angles-down": 0.35, "head/head-oval": 0.3, "head/head-age-incr": 0.7,
    "mouth/mouth-upperlip-volume-decr": 0.5, "mouth/mouth-lowerlip-volume-decr": 0.4, "eyes/l-eye-bag-incr": 0.4, "eyes/r-eye-bag-incr": 0.4,
    "eyebrows/eyebrows-trans-forward": 0.5, "eyebrows/eyebrows-trans-down": 0.4, "eyebrows/eyebrows-angle-down": 0.25,
    "torso/measure-shoulder-dist-incr": 0.3, "stomach/stomach-tone-incr": 0.3,
}
ARIADNE_SHAPE = dict(HER_SHAPE, muscle=0.30, weight=0.15)
ARIADNE_DETAILS = HER_DETAILS | {
    "nose/nose-greek-incr": 0.45, "nose/nose-point-up": 0.1, "nose/nose-scale-horiz-decr": 0.30, "eyes/l-eye-scale-incr": 0.6, "eyes/r-eye-scale-incr": 0.6,
    "eyes/l-eye-corner2-up": 0.5, "eyes/r-eye-corner2-up": 0.5, "mouth/mouth-lowerlip-volume-incr": 0.45, "mouth/mouth-angles-up": 0.55,
    "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5, "chin/chin-width-decr": 0.3,
}
# A goddess does not grow old: calm big eyes, a straight nose, and only a shadow of a smile.
AMPHITRITE_SHAPE = dict(HER_SHAPE, age=0.52, muscle=0.28, weight=0.17, cupsize=0.52)
AMPHITRITE_DETAILS = HER_DETAILS | {
    "nose/nose-greek-incr": 0.40, "nose/nose-point-up": 0.15, "nose/nose-scale-horiz-decr": 0.40, "eyes/l-eye-scale-incr": 0.7, "eyes/r-eye-scale-incr": 0.7,
    "eyes/l-eye-corner2-up": 0.4, "eyes/r-eye-corner2-up": 0.4, "cheek/l-cheek-bones-incr": 0.6, "cheek/r-cheek-bones-incr": 0.6,
    "mouth/mouth-lowerlip-volume-incr": 0.40, "mouth/mouth-upperlip-volume-incr": 0.30, "mouth/mouth-angles-up": 0.65, "chin/chin-width-decr": 0.45,
}
# A strong man who is no longer young: a broad chest, a high forehead and tired, deep eyes.
POSEIDON_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.76, muscle=0.92, weight=0.42, cupsize=0.5, firmness=0.5)
POSEIDON_DETAILS = {
    "nose/nose-greek-incr": 0.6, "nose/nose-hump-incr": 0.2, "nose/nose-scale-horiz-decr": 0.1, "chin/chin-width-incr": 0.2, "chin/chin-bones-incr": 0.4,
    "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5, "eyebrows/eyebrows-trans-forward": 0.6, "eyebrows/eyebrows-trans-down": 0.3,
    "eyebrows/eyebrows-angle-down": 0.15, "eyes/l-eye-bag-incr": 0.2, "eyes/r-eye-bag-incr": 0.2, "eyes/l-eye-scale-incr": 0.3, "eyes/r-eye-scale-incr": 0.3,
    "head/head-oval": 0.2, "neck/neck-scale-horiz-incr": 0.4, "torso/torso-muscle-pectoral-incr": 0.7, "torso/torso-muscle-dorsi-incr": 0.6,
    "torso/torso-vshape-incr": 0.5, "torso/measure-shoulder-dist-incr": 0.5, "stomach/stomach-tone-incr": 0.7,
    "arms/l-upperarm-muscle-incr": 0.5, "arms/r-upperarm-muscle-incr": 0.5, "arms/l-lowerarm-muscle-incr": 0.5, "arms/r-lowerarm-muscle-incr": 0.5,
}
# The same nose and chin as his son's, but much older. He has slept too little: tired eyes and thin cheeks, and strong arms.
DAEDALUS_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.88, muscle=0.62, weight=0.24, cupsize=0.5, firmness=0.5)
DAEDALUS_DETAILS = {
    "nose/nose-greek-incr": 0.35, "nose/nose-scale-horiz-decr": 0.15, "nose/nose-point-width-decr": 0.2, "nose/nose-hump-incr": 0.2, "head/head-oval": 0.35,
    "head/head-age-incr": 0.75, "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5, "cheek/l-cheek-volume-decr": 0.4, "cheek/r-cheek-volume-decr": 0.4,
    "eyes/l-eye-bag-incr": 0.45, "eyes/r-eye-bag-incr": 0.45, "eyes/l-eye-scale-incr": 0.35, "eyes/r-eye-scale-incr": 0.35, "chin/chin-bones-incr": 0.2,
    "eyebrows/eyebrows-trans-forward": 0.35, "mouth/mouth-angles-up": 0.25, "stomach/stomach-tone-incr": 0.3,
    "arms/l-lowerarm-muscle-incr": 0.6, "arms/r-lowerarm-muscle-incr": 0.6, "arms/l-upperarm-muscle-incr": 0.2, "arms/r-upperarm-muscle-incr": 0.2,
}
# The brother of the players and the son of Aithra: young, strong and quick, with her nose. Hungry days have made his cheeks thin.
THESEUS_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.56, muscle=0.70, weight=0.24, cupsize=0.5, firmness=0.5)
THESEUS_DETAILS = {
    "nose/nose-greek-incr": 0.4, "nose/nose-scale-horiz-decr": 0.2, "nose/nose-point-width-decr": 0.25, "head/head-oval": 0.3,
    "eyes/l-eye-scale-incr": 0.35, "eyes/r-eye-scale-incr": 0.35, "eyes/l-eye-bag-incr": 0.15, "eyes/r-eye-bag-incr": 0.15,
    "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5, "cheek/l-cheek-volume-decr": 0.25, "cheek/r-cheek-volume-decr": 0.25,
    "chin/chin-bones-incr": 0.35, "chin/chin-width-incr": 0.15, "eyebrows/eyebrows-trans-forward": 0.3, "eyebrows/eyebrows-trans-down": 0.2,
    "mouth/mouth-angles-up": 0.45, "mouth/mouth-lowerlip-volume-incr": 0.2, "stomach/stomach-tone-incr": 0.7,
    "torso/torso-vshape-incr": 0.3, "torso/measure-shoulder-dist-incr": 0.2, "arms/l-upperarm-muscle-incr": 0.2, "arms/r-upperarm-muscle-incr": 0.2,
}
# Only his body: the head is of a bull. Very strong, with long arms and a wide chest, but he has seldom eaten enough.
MINOTAUR_SHAPE = dict(HER_SHAPE, gender=1.0, age=0.60, muscle=1.0, weight=0.42, cupsize=0.5, firmness=0.5)
MINOTAUR_DETAILS = {
    "neck/neck-scale-horiz-incr": 1.0, "neck/neck-scale-depth-incr": 1.0, "torso/torso-muscle-pectoral-incr": 1.0, "torso/torso-muscle-dorsi-incr": 1.0,
    "torso/torso-vshape-incr": 0.7, "torso/torso-scale-depth-incr": 0.5, "torso/measure-shoulder-dist-incr": 1.0, "stomach/stomach-tone-incr": 1.0,
    "arms/l-upperarm-muscle-incr": 1.0, "arms/r-upperarm-muscle-incr": 1.0, "arms/l-lowerarm-muscle-incr": 1.0, "arms/r-lowerarm-muscle-incr": 1.0,
    "arms/l-upperarm-shoulder-muscle-incr": 1.0, "arms/r-upperarm-shoulder-muscle-incr": 1.0,
    "hands/l-hand-scale-incr": 0.6, "hands/r-hand-scale-incr": 0.6, "feet/l-foot-scale-incr": 0.4, "feet/r-foot-scale-incr": 0.4,
    "legs/l-lowerleg-muscle-incr": 0.7, "legs/r-lowerleg-muscle-incr": 0.7, "legs/l-upperleg-muscle-incr": 0.8, "legs/r-upperleg-muscle-incr": 0.8,
}
ATHENIAN_MAN_SHAPE = dict(ICARUS_SHAPE, age=0.45, muscle=0.50)
ATHENIAN_MAN_DETAILS = {
    "nose/nose-greek-incr": 0.35, "nose/nose-point-width-decr": 0.2, "eyes/l-eye-scale-incr": 0.35, "eyes/r-eye-scale-incr": 0.35,
    "eyes/l-eye-bag-decr": 0.4, "eyes/r-eye-bag-decr": 0.4, "head/head-oval": 0.25, "cheek/l-cheek-bones-incr": 0.35, "cheek/r-cheek-bones-incr": 0.35,
    "chin/chin-bones-incr": 0.25, "mouth/mouth-lowerlip-volume-incr": 0.25, "stomach/stomach-tone-incr": 0.4,
}
ATHENIAN_WOMAN_DETAILS = HER_DETAILS | {"nose/nose-greek-incr": 0.35, "nose/nose-point-up": 0.1, "head/head-oval": 0.5, "mouth/mouth-angles-up": 0.15}
PEOPLE = {  # shape, details, clothes, height in map tiles, and how high MPFB makes this shape
    "heroine": (HER_SHAPE, HER_DETAILS, dress, 1.65, 1.61),
    "aithra": (AITHRA_SHAPE, AITHRA_DETAILS, dress_aithra, 1.65, 1.61),
    "heracles": (HERACLES_SHAPE, HERACLES_DETAILS, dress_heracles, 1.75, 1.736),
    "icarus": (ICARUS_SHAPE, ICARUS_DETAILS, dress_icarus, 1.72, 1.66),
    "polyphemus": (POLYPHEMUS_SHAPE, POLYPHEMUS_DETAILS, dress_polyphemus, 1.75, 1.736),
    "minos": (MINOS_SHAPE, MINOS_DETAILS, dress_minos, 1.75, 1.736),
    "ariadne": (ARIADNE_SHAPE, ARIADNE_DETAILS, dress_ariadne, 1.65, 1.61),
    "amphitrite": (AMPHITRITE_SHAPE, AMPHITRITE_DETAILS, dress_amphitrite, 1.65, 1.61),
    "daedalus": (DAEDALUS_SHAPE, DAEDALUS_DETAILS, dress_daedalus, 1.75, 1.736),
    "poseidon": (POSEIDON_SHAPE, POSEIDON_DETAILS, dress_poseidon, 1.75, 1.736),
    "minotaur": (MINOTAUR_SHAPE, MINOTAUR_DETAILS, dress_minotaur, 1.75, 1.736),
    "athenian_man": (ATHENIAN_MAN_SHAPE, ATHENIAN_MAN_DETAILS, dress_athenian_man, 1.70, 1.66),
    "athenian_woman": (HER_SHAPE, ATHENIAN_WOMAN_DETAILS, dress_athenian_woman, 1.62, 1.61),
    "theseus": (THESEUS_SHAPE, THESEUS_DETAILS, dress_theseus, 1.75, 1.736),
}
shape, details, put_on_clothes, HEIGHT, made_height = PEOPLE[who]
human = HumanService.create_human(macro_detail_dict=shape, scale=0.1 * HEIGHT / made_height)
for name, weight in details.items():
    file = Path(mpfb.__file__).parent / "data" / "targets" / f"{name}.target.gz"
    TargetService.load_target(human, str(file), weight=weight, name=name.split("/")[1])
armature = HumanService.add_builtin_rig(human, "mixamo")
bpy.context.view_layer.update()

# --- The skeleton is made like the hero's: y is up, and every finger has an end ---
upright = Matrix.Rotation(radians(90), 4, "X")
armature.data.transform(upright.inverted())
armature.matrix_world = upright
bpy.context.view_layer.update()
human.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.mode_set(mode="EDIT")
for last_joint in [bone for bone in armature.data.edit_bones if "Hand" in bone.name and bone.name.endswith("3")]:
    end = armature.data.edit_bones.new(last_joint.name[:-1] + "4")
    end.head, end.tail = last_joint.tail, last_joint.tail * 2 - last_joint.head
    end.roll, end.parent, end.use_deform = last_joint.roll, last_joint, False
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()

parts = put_on_clothes(human, armature)
bpy.data.objects.remove(human)

# --- The walk is copied from the hero's skeleton, frame by frame ---
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=source)
imported = [item for item in bpy.data.objects if item not in before]
walker = next(item for item in imported if item.type == "ARMATURE")
first, last = (int(frame) for frame in walker.animation_data.action.frame_range)
scene = bpy.context.scene
names = [bone.name for bone in armature.data.bones if not bone.name.endswith(("Wing", "Fan", "Lap"))]  # parents come before their children


def rotation(matrix):
    return matrix.to_3x3().normalized()


def rest_rotations(rig):
    return {bone.name: rotation(rig.matrix_world) @ rotation(bone.matrix_local) for bone in rig.data.bones}


def joint(rig, name):
    return rig.matrix_world @ rig.data.bones[BONE + name].head_local


def leg_length(rig):
    hip, knee, foot = (joint(rig, name) for name in ("LeftUpLeg", "LeftLeg", "LeftFoot"))
    return (hip - knee).length + (knee - foot).length


def has_own_rest_direction(name):
    """Arms and legs of the two bodies rest in different directions; the difference is taken away."""
    return any(word in name for word in ("Arm", "Hand", "UpLeg", "LeftLeg", "RightLeg"))


# How much of the hero's swing she keeps: her steps are lighter than his.
SWING = {"UpLeg": 0.88, "Leg": 0.90, "Arm": 0.75, "ForeArm": 0.80}
HEAD_UP = Quaternion((1, 0, 0), radians(-15))  # he looks at the ground, she looks ahead
RIGHT_ARM_INWARDS = Quaternion((0, 0, 1), radians(10))  # his right hand swings far to the side

her_rest, his_rest = rest_rotations(armature), rest_rotations(walker)
up_the_bone = Vector((0, 1, 0))
turns = {}
for name in names:
    turn = Matrix.Identity(3)
    if has_own_rest_direction(name):
        turn = (her_rest[name] @ up_the_bone).rotation_difference(his_rest[name] @ up_the_bone).to_matrix()
    turns[name] = turn @ her_rest[name]

wanted, his_hips = {}, {}
for frame in range(first, last + 1):
    scene.frame_set(frame)
    his_hips[frame] = walker.matrix_world @ walker.pose.bones[BONE + "Hips"].head
    for name in names:
        moved = rotation(walker.matrix_world) @ rotation(walker.pose.bones[name].matrix)
        wanted[frame, name] = (moved @ his_rest[name].transposed() @ turns[name]).to_quaternion()

for name in names:
    share = SWING.get(name.removeprefix(BONE).removeprefix("Left").removeprefix("Right"), 1)
    middle = Quaternion((0, 0, 0, 0))
    for frame in range(first, last):
        q = wanted[frame, name]
        middle = middle + (q if q.dot(wanted[first, name]) > 0 else -q)
    middle.normalize()
    for frame in range(first, last + 1):
        q = middle.slerp(wanted[frame, name], share)
        if name.startswith(BONE + "Right") and ("Arm" in name or "Hand" in name):
            q = RIGHT_ARM_INWARDS @ q
        if name == BONE + "Head":
            q = HEAD_UP @ q
        wanted[frame, name] = q

size = leg_length(armature) / leg_length(walker)
drift = his_hips[last] - his_hips[first]
his_hips_rest, her_hips_rest = joint(walker, "Hips"), joint(armature, "Hips")
walk = bpy.data.actions.new("walk")
armature.animation_data_create()
armature.animation_data.action = walk
hips = armature.pose.bones[BONE + "Hips"]
to_armature = armature.matrix_world.inverted()
body = parts[0]


def lowest_point():
    seen = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = seen.to_mesh()
    height = min(vertex.co.z for vertex in mesh.vertices)
    seen.to_mesh_clear()
    return height


for item in parts[1:]:
    item.hide_viewport = True  # faster
heights = []
for frame in range(first, last + 1):
    scene.frame_set(frame)
    away = his_hips[frame] - his_hips_rest - drift * (frame - first) / (last - first)
    for name in names:
        bone = armature.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        if bone.parent:
            head = (bone.parent.matrix @ bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local).translation
        else:
            head = to_armature @ (her_hips_rest + away * size)
        turned = rotation(to_armature) @ wanted[frame, name].to_matrix()
        bone.matrix = Matrix.Translation(head) @ turned.to_4x4()
        bpy.context.view_layer.update()
        bone.keyframe_insert("rotation_quaternion", frame=frame)
    hips.keyframe_insert("location", frame=frame)
    heights.append(lowest_point())

# One foot always touches the ground.
up = (rotation(armature.matrix_world) @ rotation(hips.bone.matrix_local)).transposed() @ Vector((0, 0, 1))
for i, frame in enumerate(range(first, last + 1)):
    scene.frame_set(frame)
    near = [heights[(i + k) % (len(heights) - 1)] for k in (-1, 0, 1)]
    hips.location -= up * sum(near) / 3
    hips.keyframe_insert("location", frame=frame)

for item in imported:
    bpy.data.objects.remove(item)

# --- Everything else she does the same way as the hero, only in her own size ---
body.hide_viewport = True
poser = Poser(armature, scene, HEIGHT / HERO_HEIGHT)
moves = make_moves(poser, first, rake_gently, HER_SWORD_RUN, FEET_CLOSER)
if who == "aithra":
    moves |= make_lantern_moves(poser, walk)
if who == "heracles":
    moves |= make_club_moves(poser)
if who == "icarus":
    moves |= make_sitting(poser) | make_flight(poser)
if who == "polyphemus":
    moves |= make_giant_moves(poser, walk)
if who == "minos":
    moves |= make_ring_throw(poser)
if who == "ariadne":
    moves |= make_thread_toss(poser)
if who == "daedalus":
    moves |= make_mason_moves(poser) | make_flying(poser)
if who == "poseidon":
    moves |= make_trident_moves(poser, walk)
if who == "theseus":
    moves |= make_wounded_sitting(poser)
if who == "minotaur":
    moves |= make_minotaur_moves(poser, walk, moves["run"])
if who.startswith("athenian"):
    moves |= make_athenian_moves(poser)
if who == "amphitrite":
    moves |= make_giving(poser)
if who != "heroine":  # only players fight, leap over bulls and catch
    moves = {name: move for name, move in moves.items() if name not in hero_skills.NAMES + hero_wave.NAMES + hero_leap.NAMES + hero_catch.NAMES + hero_torch.NAMES}
for item in parts:
    item.hide_viewport = False

# --- Export ---
export(armature, (walk, *moves.values()), target)
for part in parts:
    print("Triangles:", part.name, sum(len(p.vertices) - 2 for p in part.data.polygons))

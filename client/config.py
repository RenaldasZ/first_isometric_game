"""Client-side settings: window, camera and colors."""
from pathlib import Path

SERVER_URL = "ws://127.0.0.1:8000/"
KEYS_FILE = Path.home() / ".isometric_game" / "player.json"  # see client/core/key.py
ASSETS = Path(__file__).resolve().parents[1] / "assets"
HERO_MODEL = ASSETS / "models" / "hero.glb"
HEROINE_MODEL = ASSETS / "models" / "heroine.glb"
AITHRA_MODEL = ASSETS / "models" / "aithra.glb"
HERACLES_MODEL = ASSETS / "models" / "heracles.glb"
ICARUS_MODEL = ASSETS / "models" / "icarus.glb"
POLYPHEMUS_MODEL = ASSETS / "models" / "polyphemus.glb"
MINOS_MODEL = ASSETS / "models" / "minos.glb"
ARIADNE_MODEL = ASSETS / "models" / "ariadne.glb"
THESEUS_MODEL = ASSETS / "models" / "theseus.glb"
MINOTAUR_MODEL = ASSETS / "models" / "minotaur.glb"
ATHENIAN_MAN_MODEL = ASSETS / "models" / "athenian_man.glb"
ATHENIAN_WOMAN_MODEL = ASSETS / "models" / "athenian_woman.glb"
DAEDALUS_MODEL = ASSETS / "models" / "daedalus.glb"
BULL_MODEL = ASSETS / "models" / "bull.glb"
AMPHITRITE_MODEL = ASSETS / "models" / "amphitrite.glb"
POSEIDON_MODEL = ASSETS / "models" / "poseidon.glb"
BOAR_MODEL = ASSETS / "models" / "boar.glb"
WOLF_MODEL = ASSETS / "models" / "wolf.glb"
SHEEP_MODEL = ASSETS / "models" / "sheep.glb"
LYCAON_MODEL = ASSETS / "models" / "lycaon.glb"
BOAR_LEADER_MODEL = ASSETS / "models" / "boar_leader.glb"
TEXTURES = ASSETS / "textures"
SOUNDS = ASSETS / "sounds"
FONTS = ASSETS / "fonts"

WINDOW_SIZE = (1600, 900)
ZOOM_START, ZOOM_MIN, ZOOM_MAX = 7, 3, 30  # map tiles visible from top to bottom

FOREST_ZOOM_MAX = 16  # farther away nothing but the tops of the trees would be seen
CAVE_ZOOM_MAX = 15
CRETE_ZOOM_MAX, HALL_ZOOM_MAX, YARD_ZOOM_MAX, LABYRINTH_ZOOM_MAX, SEABED_ZOOM_MAX = 20, 16, 19, 14, 20

GOLD_COLOR = "#e3a53a"
LOCAL_PLAYER_COLOR = "#e0b040"
OTHER_PLAYER_COLOR = "#3d7bd9"
FRIEND_COLOR = "#6fbf73"
ENEMY_COLOR = "#d8402f"
HP_COLOR = "#4fb84a"
PLAYER_HURT_COLOR = "#ff5040"  # numbers that show lost HP
ENEMY_HURT_COLOR = "#ffd95a"

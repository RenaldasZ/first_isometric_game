"""Client-side settings: window, camera, colors and speed."""
from pathlib import Path

SERVER_URL = "ws://127.0.0.1:8000/"
HERO_MODEL = Path(__file__).resolve().parents[1] / "assets" / "models" / "hero.glb"

WINDOW_SIZE = (1600, 900)
ZOOM_START, ZOOM_MIN, ZOOM_MAX = 7, 3, 30  # map tiles visible from top to bottom

PLAYER_SPEED = 4.0  # tiles per second

SEA_COLOR = "#1b6f8f"
GROUND_COLOR = "#c2a36b"
GRID_LINE_COLOR = "#a3854f"
GOLD_COLOR = "#e0b040"
LOCAL_PLAYER_COLOR = "#e0b040"
OTHER_PLAYER_COLOR = "#3d7bd9"

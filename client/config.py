"""Client-side settings: window, colors, sizes and speed."""
from pathlib import Path

SERVER_URL = "ws://127.0.0.1:8000/"
SPRITES_DIR = Path(__file__).resolve().parents[1] / "assets" / "media"

SCREEN_WIDTH = 1800
SCREEN_HEIGHT = 900
FPS = 60

TILE_WIDTH = 192
TILE_HEIGHT = 96
SPRITE_SIZE = (150, 150)

PLAYER_SPEED = 4.0  # tiles per second

BACKGROUND_COLOR = (0, 128, 128)
TILE_COLOR = (153, 101, 21)
GRID_LINE_COLOR = (0, 0, 0)
PLAYER_TILE_COLOR = (255, 0, 0)
OTHER_PLAYER_TILE_COLOR = (0, 0, 255)
HOVER_COLOR = (255, 0, 0)
TEXT_COLOR = (255, 255, 255)

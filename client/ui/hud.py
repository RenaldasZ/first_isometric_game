import pygame

from client.config import TEXT_COLOR


def draw_hud(
    screen: pygame.Surface, font: pygame.font.Font, is_connected: bool, player_count: int
) -> None:
    lines = [
        f"Status: {'Connected' if is_connected else 'Disconnected'}",
        f"Players Online: {player_count}",
    ]
    for i, line in enumerate(lines):
        screen.blit(font.render(line, True, TEXT_COLOR), (10, 10 + i * 40))

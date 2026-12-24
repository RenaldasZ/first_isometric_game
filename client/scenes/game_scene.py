import pygame

from client.config import (
    BACKGROUND_COLOR, FPS, GRID_LINE_COLOR, HOVER_COLOR, OTHER_PLAYER_TILE_COLOR,
    PLAYER_TILE_COLOR, TILE_COLOR, TILE_HEIGHT, TILE_WIDTH,
)
from client.core.grid import cart_to_iso, draw_tile, iso_to_cart
from client.core.input import InputHandler
from client.core.network import Network
from client.core.sprites import Sprites
from client.core.state import GameState
from client.ui.hud import draw_hud
from shared.world import GRID_HEIGHT, GRID_WIDTH, Tile, in_bounds, neighbor


class GameScene:
    """The main game loop: read input, update the world, draw it."""

    def __init__(self, screen: pygame.Surface, sprites: Sprites, network: Network) -> None:
        self.screen = screen
        self.sprites = sprites
        self.network = network
        self.state = GameState()
        self.input = InputHandler()
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 36)
        self.camera = (0, 0)  # screen offset that keeps the local player centered

    def run(self) -> None:
        while True:
            delta_time = self.clock.tick(FPS) / 1000
            events = pygame.event.get()
            if any(event.type == pygame.QUIT for event in events):
                return
            self.update(events, delta_time)
            self.draw()
            pygame.display.flip()

    def update(self, events: list[pygame.event.Event], delta_time: float) -> None:
        for message in self.network.poll():
            self.state.apply_message(message)
        for player in self.state.players.values():
            player.update(delta_time)

        player = self.state.player
        if not player:
            return
        self._center_camera(player.position)

        if not self.network.is_connected:
            self.input.reset()
            return
        direction = self.input.next_step(events, player, self._tile_at)
        if not direction or not neighbor(player.tile, direction):
            return
        if self.network.send_move(direction):
            self.state.predict_move(direction)

    def draw(self) -> None:
        self.screen.fill(BACKGROUND_COLOR)
        if self.state.player:
            self._draw_ground()
            self._draw_players()
        draw_hud(self.screen, self.font, self.network.is_connected, len(self.state.players))

    def _draw_ground(self) -> None:
        view = self.screen.get_rect()
        for y in range(GRID_HEIGHT):
            for x in range(GRID_WIDTH):
                left, top = self._to_screen((x, y))
                if view.colliderect(left - TILE_WIDTH // 2, top, TILE_WIDTH, TILE_HEIGHT):
                    draw_tile(self.screen, left, top, TILE_COLOR)
                    draw_tile(self.screen, left, top, GRID_LINE_COLOR, line_width=1)

    def _draw_players(self) -> None:
        # Far to near, so closer players cover the ones behind them.
        players = sorted(self.state.players.values(), key=lambda p: sum(p.position))
        for player in players:
            is_local = player is self.state.player
            color = PLAYER_TILE_COLOR if is_local else OTHER_PLAYER_TILE_COLOR
            draw_tile(self.screen, *self._to_screen(player.position), color)

        hovered = self._tile_at(pygame.mouse.get_pos())
        if in_bounds(hovered):
            draw_tile(self.screen, *self._to_screen(hovered), HOVER_COLOR, line_width=2)

        for player in players:
            sprite = self.sprites[player.direction]
            self.screen.blit(sprite, sprite.get_rect(center=self._to_screen(player.position)))

    def _center_camera(self, position: tuple[float, float]) -> None:
        iso_x, iso_y = cart_to_iso(*position)
        width, height = self.screen.get_size()
        self.camera = (round(width / 2 - iso_x), round(height / 2 - iso_y))

    def _to_screen(self, position: tuple[float, float]) -> tuple[int, int]:
        iso_x, iso_y = cart_to_iso(*position)
        return round(iso_x + self.camera[0]), round(iso_y + self.camera[1])

    def _tile_at(self, point: tuple[int, int]) -> Tile:
        return iso_to_cart(point[0] - self.camera[0], point[1] - self.camera[1])

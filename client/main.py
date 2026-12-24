"""Client entrypoint. Run from the project root: python -m client.main [--server ws://host:8000/]"""
import argparse
import logging

import pygame

from client.config import SCREEN_HEIGHT, SCREEN_WIDTH, SERVER_URL, SPRITES_DIR
from client.core.network import Network
from client.core.sprites import load_sprites
from client.scenes.game_scene import GameScene


def main() -> None:
    parser = argparse.ArgumentParser(description="Isometric multiplayer client")
    parser.add_argument("--server", default=SERVER_URL, help="WebSocket URL (default: %(default)s)")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Isometric Multiplayer (Client)")

    network = Network(args.server)
    scene = GameScene(screen, load_sprites(SPRITES_DIR), network)
    network.start()
    try:
        scene.run()
    except KeyboardInterrupt:
        pass
    finally:
        network.stop()
        pygame.quit()


if __name__ == "__main__":
    main()

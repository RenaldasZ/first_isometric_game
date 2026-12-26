"""Client entrypoint. Run from the project root: python -m client.main [--server ws://host:8000/]"""
import argparse
import logging
from pathlib import Path

from panda3d.core import AntialiasAttrib, loadPrcFileData
from ursina import Ursina, scene

from client.config import KEY_FILE, SERVER_URL, WINDOW_SIZE
from client.core.key import load_key
from client.core.network import Network
from client.core.pace import keep_pace, prepare_pace
from client.scenes.game_scene import GameScene


def main() -> None:
    parser = argparse.ArgumentParser(description="3D isometric multiplayer client")
    parser.add_argument("--server", default=SERVER_URL, help="WebSocket URL (default: %(default)s)")
    parser.add_argument(
        "--key", type=Path, default=KEY_FILE,
        help="file with your secret key; another file is like another person (default: %(default)s)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Smooth edges. This must be requested before the window opens.
    loadPrcFileData("", "framebuffer-multisample 1\nmultisamples 4")
    prepare_pace()
    app = Ursina(
        title="Isometric Multiplayer", size=WINDOW_SIZE, borderless=False, development_mode=False
    )
    keep_pace(app)
    scene.setAntialias(AntialiasAttrib.MMultisample)

    network = Network(args.server, load_key(args.key))
    GameScene(network)
    network.start()
    try:
        app.run()
    finally:
        network.stop()


if __name__ == "__main__":
    main()

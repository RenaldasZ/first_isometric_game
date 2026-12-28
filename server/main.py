"""Server entrypoint. Run from the project root: python -m server.main"""
import logging

import uvicorn
from watchfiles import PythonFilter, run_process

from server.app import create_app
from server.config import settings
from server.game import Game
from server.storage import Storage


def serve() -> None:
    logging.basicConfig(
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logging.getLogger("watchfiles").setLevel(logging.WARNING)
    app = create_app(Game(Storage(settings.DATABASE)))
    uvicorn.run(
        app, host=settings.HOST, port=settings.PORT,
        ssl_certfile=settings.CERTIFICATE, ssl_keyfile=settings.CERTIFICATE_KEY,
    )


def say_restarting(_changes) -> None:
    print("The code has changed, restarting the server...", flush=True)


if __name__ == "__main__":
    if settings.DEBUG:
        # Starts the server again whenever you save its code. The old one is stopped even while people
        # are playing: their clients connect to the new one by themselves.
        run_process(
            "server", "shared", target=serve, callback=say_restarting,
            watch_filter=PythonFilter(), sigint_timeout=1,
        )
    else:
        serve()

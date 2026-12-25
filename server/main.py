"""Server entrypoint. Run from the project root: python -m server.main"""
import logging

import uvicorn

from server.app import create_app
from server.config import settings
from server.game import Game
from server.storage import Storage

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = create_app(Game(Storage(settings.DATABASE)))

if __name__ == "__main__":
    uvicorn.run(
        "server.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        reload_dirs=["server", "shared"] if settings.DEBUG else None,
    )

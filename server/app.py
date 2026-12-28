import logging

from litestar import Litestar, WebSocket
from litestar.handlers import WebsocketListener
from pydantic import ValidationError

from server.game import Game
from server.messages import request_parser

logger = logging.getLogger(__name__)


def create_app(game: Game) -> Litestar:
    class GameWebSocket(WebsocketListener):
        path = "/"

        async def on_disconnect(self, socket: WebSocket) -> None:
            game.leave(socket)

        async def on_receive(self, socket: WebSocket, data: str) -> None:
            try:
                request = request_parser.validate_json(data)
            except ValidationError as error:
                # Without the message itself: it can have somebody's password in it.
                logger.warning("Ignored an invalid message: %s", sorted({e["type"] for e in error.errors()}))
                return
            game.handle(socket, request)

    return Litestar([GameWebSocket], lifespan=[game.running])

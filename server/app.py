import logging

from litestar import Litestar, WebSocket
from litestar.handlers import WebsocketListener
from pydantic import ValidationError

from server.game import Game
from server.messages import MoveRequest

logger = logging.getLogger(__name__)


def create_app() -> Litestar:
    game = Game()

    class GameWebSocket(WebsocketListener):
        path = "/"

        async def on_accept(self, socket: WebSocket) -> None:
            await game.join(socket)

        async def on_disconnect(self, socket: WebSocket) -> None:
            await game.leave(socket)

        async def on_receive(self, socket: WebSocket, data: str) -> None:
            try:
                request = MoveRequest.model_validate_json(data)
            except ValidationError:
                logger.warning("Ignored invalid message: %.200s", data)
                return
            await game.move(socket, request.move)

    return Litestar([GameWebSocket])

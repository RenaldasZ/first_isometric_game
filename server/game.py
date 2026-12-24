"""Authoritative game state: who is online, where they are, and who gets told about it."""
import logging
import uuid
from dataclasses import dataclass, field

from litestar import WebSocket
from pydantic import BaseModel

from server.messages import (
    InitEvent, PlayerInfo, PlayerJoinEvent, PlayerLeaveEvent, PlayerUpdateEvent,
)
from shared.world import SPAWN_TILE, Direction, Tile, neighbor

logger = logging.getLogger(__name__)


@dataclass
class Player:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    position: Tile = SPAWN_TILE
    direction: Direction = "down"


class Game:
    def __init__(self) -> None:
        self.players: dict[WebSocket, Player] = {}

    async def join(self, socket: WebSocket) -> None:
        player = Player()
        self.players[socket] = player
        logger.info("Player joined: %s", player.id)

        everyone = {
            p.id: PlayerInfo(position=p.position, direction=p.direction)
            for p in self.players.values()
        }
        await self._send(socket, InitEvent(client_id=player.id, players=everyone))
        await self._broadcast(
            PlayerJoinEvent(id=player.id, position=player.position, direction=player.direction),
            exclude=socket,
        )

    async def leave(self, socket: WebSocket) -> None:
        player = self.players.pop(socket, None)
        if player:
            logger.info("Player left: %s", player.id)
            await self._broadcast(PlayerLeaveEvent(id=player.id))

    async def move(self, socket: WebSocket, direction: Direction) -> None:
        """Move a player one tile.

        The sender always gets a reply, even when the move is rejected: the
        client counts replies to know when it can compare positions.
        """
        player = self.players.get(socket)
        if not player:
            return

        target = neighbor(player.position, direction)
        if target:
            player.position = target
            player.direction = direction

        event = PlayerUpdateEvent(
            id=player.id, position=player.position, direction=player.direction
        )
        if target:
            await self._broadcast(event)
        else:
            await self._send(socket, event)

    async def _broadcast(self, message: BaseModel, exclude: WebSocket | None = None) -> None:
        # Copy: players can join or leave while we are awaiting a send.
        for socket in list(self.players):
            if socket is not exclude:
                await self._send(socket, message)

    @staticmethod
    async def _send(socket: WebSocket, message: BaseModel) -> None:
        try:
            await socket.send_text(message.model_dump_json())
        except Exception as error:
            # The disconnect hook removes the player; one dead socket must not stop a broadcast.
            logger.warning("Could not send to a client: %s", error)

"""JSON messages exchanged with clients."""
from typing import Literal

from pydantic import BaseModel

from shared.world import Direction, Tile


# --- Client -> server ---

class MoveRequest(BaseModel):
    move: Direction


# --- Server -> client ---

class PlayerInfo(BaseModel):
    position: Tile
    direction: Direction


class InitEvent(BaseModel):
    """Sent once to a new client. `players` includes the client's own player."""

    type: Literal["init"] = "init"
    client_id: str
    players: dict[str, PlayerInfo]


class PlayerJoinEvent(PlayerInfo):
    type: Literal["player_join"] = "player_join"
    id: str


class PlayerUpdateEvent(PlayerInfo):
    type: Literal["player_update"] = "player_update"
    id: str


class PlayerLeaveEvent(BaseModel):
    type: Literal["player_leave"] = "player_leave"
    id: str

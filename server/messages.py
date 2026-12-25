"""JSON messages exchanged with clients. A unit is a player or an enemy."""
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter, field_validator

from shared.profile import Profile, is_good_name
from shared.units import Kind
from shared.world import Direction, Tile


# --- Client -> server ---

class HelloRequest(BaseModel):
    """The first message of every client. The key is a secret that tells whose characters to show."""

    type: Literal["hello"]
    key: str = Field(min_length=20, max_length=100)


class PlayRequest(BaseModel):
    """Enter the game with one of your characters."""

    type: Literal["play"]
    character_id: str


class DeleteRequest(BaseModel):
    type: Literal["delete"]
    character_id: str


class CreateRequest(BaseModel):
    """Make a new character and enter the game with it."""

    type: Literal["create"]
    profile: Profile

    @field_validator("profile")
    @classmethod
    def check_name(cls, profile: Profile) -> Profile:
        if not is_good_name(profile.name):
            raise ValueError("bad name")
        return profile


class MoveRequest(BaseModel):
    type: Literal["move"]
    direction: Direction


class AttackRequest(BaseModel):
    type: Literal["attack"]
    target_id: str


Request = HelloRequest | CreateRequest | PlayRequest | DeleteRequest | MoveRequest | AttackRequest
request_parser: TypeAdapter[Request] = TypeAdapter(Request)


# --- Server -> client ---

class CharacterInfo(BaseModel):
    id: str  # its unit in the game has the same id
    profile: Profile
    is_playing: bool  # in the game right now, in another window


class CharactersEvent(BaseModel):
    """The reply to a hello or a delete: all characters of this person."""

    type: Literal["characters"] = "characters"
    characters: list[CharacterInfo]


class RefusedEvent(BaseModel):
    """The client could not enter the game or delete a character."""

    type: Literal["refused"] = "refused"
    reason: Literal["name_taken", "too_many", "playing", "unknown"]


class UnitInfo(BaseModel):
    kind: Kind
    position: Tile
    direction: Direction
    hp: int
    profile: Profile | None = None  # only players have one


class InitEvent(BaseModel):
    """Sent once to a new client. `units` includes the client's own player."""

    type: Literal["init"] = "init"
    client_id: str
    units: dict[str, UnitInfo]


class SpawnEvent(UnitInfo):
    """A unit appeared: a player joined, or someone came back to life."""

    type: Literal["spawn"] = "spawn"
    id: str


class LeaveEvent(BaseModel):
    type: Literal["leave"] = "leave"
    id: str


class MoveEvent(BaseModel):
    type: Literal["move"] = "move"
    id: str
    position: Tile
    direction: Direction


class AttackEvent(BaseModel):
    """A unit started an attack. Whether it hits is known only after its strike delay."""

    type: Literal["attack"] = "attack"
    id: str
    target_id: str


class HpEvent(BaseModel):
    """0 means the unit died."""

    type: Literal["hp"] = "hp"
    id: str
    hp: int

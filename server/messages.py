"""JSON messages exchanged with clients. A unit is a player or an enemy."""
from math import hypot
from typing import Literal

from pydantic import BaseModel, Field, FiniteFloat, TypeAdapter, field_validator, model_validator

from shared.account import is_easy_password, is_good_password
from shared.chat import MESSAGE_LENGTH, clean_message
from shared.profile import Profile, is_good_name
from shared.forest import FEATHERS
from shared.homecoming import Stage
from shared.minotaur import Stage as MinotaurStage
from shared.quests import Quest
from shared.units import Gait, Kind, Weapon
from shared.world import HAY_TILES, VEGETABLES, Direction, PlaceName, Tile


# --- Client -> server ---

class HelloRequest(BaseModel):
    """The first message of every client."""

    type: Literal["hello"]
    key: str | None = Field(None, max_length=100)  # the secret from the last signing in
    old_key: str | None = Field(None, max_length=100)  # from the time before there were accounts


class AccountRequest(BaseModel):
    name: str
    password: str

    @field_validator("name")
    @classmethod
    def check_name(cls, name: str) -> str:
        if not is_good_name(name):
            raise ValueError("bad name")
        return name

    @field_validator("password")
    @classmethod
    def check_password(cls, password: str) -> str:
        if not is_good_password(password):
            raise ValueError("bad password")
        return password


class SignInRequest(AccountRequest):
    type: Literal["sign_in"]


class NewPasswordRequest(AccountRequest):
    @model_validator(mode="after")
    def check_strength(self) -> "NewPasswordRequest":
        if is_easy_password(self.password, self.name):
            raise ValueError("easy password")
        return self


class RegisterRequest(NewPasswordRequest):
    """Make a new account and sign in. The characters of the old key will belong to it."""

    type: Literal["register"]


class ChangePasswordRequest(NewPasswordRequest):
    """Someone may sit at a computer that is signed in, so the old password is needed too."""

    type: Literal["change_password"]
    old_password: str = Field(max_length=100)


class SignOutRequest(BaseModel):
    type: Literal["sign_out"]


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


class SkillRequest(BaseModel):
    """One of the two strong blows or the wave, see shared/skills.py. way: where the player looks."""

    type: Literal["skill"]
    slot: Literal[0, 1, 2]
    way: tuple[FiniteFloat, FiniteFloat]

    @field_validator("way")
    @classmethod
    def check_way(cls, way: tuple[float, float]) -> tuple[float, float]:
        if not 0.01 < hypot(*way) < 1000:
            raise ValueError("not a direction")
        return way


class TalkRequest(BaseModel):
    """A conversation has ended: with whoever is near, see who_listens in shared/quests.py."""

    type: Literal["talk"]


class HeardRequest(BaseModel):
    """The player has read what Polyphemus says before the fight, or after it."""

    type: Literal["heard"]


class TakeRequest(BaseModel):
    """Take the pitchfork that leans on the house."""

    type: Literal["take"]


class PickRequest(BaseModel):
    """Pull out one of the ripe vegetables."""

    type: Literal["pick"]
    vegetable: int = Field(ge=0, lt=len(VEGETABLES))


class GatherRequest(BaseModel):
    """Take one of the feathers by the stream."""

    type: Literal["gather"]
    feather: int = Field(ge=0, lt=len(FEATHERS))


class EatRequest(BaseModel):
    """Eat the food from Aithra."""

    type: Literal["eat"]


class SayRequest(BaseModel):
    """A message to everyone in the game."""

    type: Literal["say"]
    text: str = Field(max_length=MESSAGE_LENGTH)

    @field_validator("text")
    @classmethod
    def clean(cls, text: str) -> str:
        text = clean_message(text)
        if not text:
            raise ValueError("nothing is said")
        return text


class BlowRequest(BaseModel):
    """Blow into the seashell to call a cyclops."""

    type: Literal["blow"]


class HeaveRequest(BaseModel):
    """Try to lift the heavy stone."""

    type: Literal["heave"]


class DriftRequest(BaseModel):
    """The wave of the last night has carried the player away. Only their own client shows it."""

    type: Literal["drift"]


class SailRequest(BaseModel):
    """Take the boat over the sea."""

    type: Literal["sail"]


class DepartRequest(BaseModel):
    """The player and Icarus have sailed away to Crete. Only their own client shows it."""

    type: Literal["depart"]


class DoorRequest(BaseModel):
    """Go into the cave, or out of it."""

    type: Literal["door"]


class DiveRequest(BaseModel):
    """Down to the bottom of the sea, or up from it."""

    type: Literal["dive"]


class LeapRequest(BaseModel):
    """Over the bull that runs at the player now."""

    type: Literal["leap"]


class NameRequest(BaseModel):
    """Call the Minotaur by his real name."""

    type: Literal["name"]


class LeadRequest(BaseModel):
    """Lead everybody out of the labyrinth along the thread. Only their own client shows how it gets dark."""

    type: Literal["lead"]


class GoHomeRequest(BaseModel):
    """The end of the third chapter: the player has sailed away from Crete."""

    type: Literal["go_home"]


class WaxRequest(BaseModel):
    """Reach into the hollow tree."""

    type: Literal["wax"]


class RakeRequest(BaseModel):
    """One stroke with the pitchfork at a pile of hay."""

    type: Literal["rake"]
    pile: int = Field(ge=0, lt=len(HAY_TILES))


Request = (
    HelloRequest | SignInRequest | RegisterRequest | ChangePasswordRequest | SignOutRequest
    | CreateRequest | PlayRequest | DeleteRequest
    | MoveRequest | AttackRequest | SkillRequest | TalkRequest | TakeRequest | RakeRequest | PickRequest | EatRequest
    | GatherRequest | WaxRequest | LeapRequest | NameRequest | LeadRequest | GoHomeRequest
    | SayRequest | BlowRequest | HeaveRequest | DriftRequest | SailRequest | DepartRequest | DoorRequest | DiveRequest | HeardRequest
)
request_parser: TypeAdapter[Request] = TypeAdapter(Request)


# --- Server -> client ---

class CharacterInfo(BaseModel):
    id: str  # its unit in the game has the same id
    profile: Profile
    is_playing: bool  # in the game right now, in another window
    weapon: Weapon | None
    level: int
    place: PlaceName  # the client makes it ready before the player enters


class SignedOutEvent(BaseModel):
    """The client has to sign in first."""

    type: Literal["signed_out"] = "signed_out"
    old_characters: list[str]  # names of those that a new account would get


class SignedInEvent(BaseModel):
    """The client keeps the key and says hello with it the next time."""

    type: Literal["signed_in"] = "signed_in"
    name: str
    key: str


class CharactersEvent(BaseModel):
    """The reply to signing in, a hello or a delete: all characters of this person."""

    type: Literal["characters"] = "characters"
    characters: list[CharacterInfo]


class RefusedEvent(BaseModel):
    """The client could not sign in, enter the game or delete a character."""

    type: Literal["refused"] = "refused"
    reason: Literal[
        "account_taken", "wrong_password", "too_often", "failed", "name_taken", "too_many", "playing", "unknown"
    ]


class UnitInfo(BaseModel):
    kind: Kind
    position: Tile
    direction: Direction
    hp: int
    max_hp: int
    profile: Profile | None = None  # only players have one
    weapon: Weapon | None = None  # new players have empty hands; enemies do not need it
    level: int = 1  # enemies do not have levels
    came_for: set[str] = set()  # the players for whom a cyclops came, or whom a pack hunts


class CaveEvent(BaseModel):
    """What happens in the cave now, see shared/homecoming.py. seconds: how long ago it began."""

    type: Literal["cave"] = "cave"
    stage: Stage
    seconds: float
    broken_pillars: list[int] = []
    is_smoky: bool = False  # Polyphemus has struck the fire and sees nothing


class MinotaurEvent(BaseModel):
    """What happens in the dark hall now, see shared/minotaur.py. seconds: how long ago it began."""

    type: Literal["minotaur"] = "minotaur"
    stage: MinotaurStage
    seconds: float
    broken_pillars: list[int] = []


class ActEvent(BaseModel):
    """What the Minotaur does, besides running. toward: the pillar that he breaks."""

    type: Literal["act"] = "act"
    id: str
    name: Literal["hear", "break"]
    position: Tile
    toward: Tile | None = None


class NamedEvent(BaseModel):
    """A player has called the Minotaur by his name."""

    type: Literal["named"] = "named"
    id: str
    words: str


class StonesEvent(BaseModel):
    """A pillar has broken, and in a moment stones will fall from the roof."""

    type: Literal["stones"] = "stones"
    places: list[Tile]
    falls_in: float  # seconds


class InitEvent(BaseModel):
    """Sent to a new player, and again when they come to another place, which the quest names.

    `units` are those who are there, with the client's own player.
    """

    type: Literal["init"] = "init"
    client_id: str
    units: dict[str, UnitInfo]
    quest: Quest
    xp: int
    cave: CaveEvent | None = None  # only for those who are there
    minotaur: MinotaurEvent | None = None  # the same, in the labyrinth


class ProgressEvent(BaseModel):
    """Sent only to the player whose task has moved forward or who has gained experience."""

    type: Literal["progress"] = "progress"
    quest: Quest
    xp: int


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
    gait: Gait = "walk"  # only matters for animals


class AttackEvent(BaseModel):
    """A unit started an attack. Whether it hits is known only after its strike delay."""

    type: Literal["attack"] = "attack"
    id: str
    target_id: str


class SkillEvent(BaseModel):
    """A player started a strong blow."""

    type: Literal["skill"] = "skill"
    id: str
    slot: int
    way: tuple[float, float]


class PushEvent(BaseModel):
    """The wave has thrown an enemy back. For KNOCK_TIME it cannot do anything."""

    type: Literal["push"] = "push"
    id: str
    position: Tile


class RockEvent(BaseModel):
    """Polyphemus has a rock in his hand, and now he knows where he will throw it."""

    type: Literal["rock"] = "rock"
    id: str
    end: tuple[float, float]  # on the map
    hits_pillar: bool  # then it hurts nobody
    flies_for: float  # seconds, after it leaves his hand


class PillarEvent(BaseModel):
    """A rock has broken one of the pillars in the cave."""

    type: Literal["pillar"] = "pillar"
    pillar: int


class SmokeEvent(BaseModel):
    """Polyphemus has struck the fire. From now on he sees nothing."""

    type: Literal["smoke"] = "smoke"


class SlamEvent(BaseModel):
    """A cyclops lifts his club to strike the ground around him."""

    type: Literal["slam"] = "slam"
    id: str


class RoarEvent(BaseModel):
    type: Literal["roar"] = "roar"
    id: str


class ScrapeEvent(BaseModel):
    """An angry boar turns to a player and scrapes the ground."""

    type: Literal["scrape"] = "scrape"
    id: str
    target_id: str


class ChargeEvent(BaseModel):
    """In a moment the boar will run straight to this tile."""

    type: Literal["charge"] = "charge"
    id: str
    end: Tile


class GoreEvent(BaseModel):
    """A running boar has hit a player with its tusks and stopped."""

    type: Literal["gore"] = "gore"
    id: str
    target_id: str
    position: Tile


class DazeEvent(BaseModel):
    """A boar has missed. It stands dizzy at the end of its way."""

    type: Literal["daze"] = "daze"
    id: str
    position: Tile


class HurryEvent(BaseModel):
    """A player tried to leap over the bull too early."""

    type: Literal["hurry"] = "hurry"
    id: str


class LeapEvent(BaseModel):
    """A player leaps over the running bull. way: where they look; over: where the bull is under them; end: where they land."""

    type: Literal["leap"] = "leap"
    id: str
    way: tuple[float, float]
    over: tuple[float, float]
    end: Tile
    meets_in: float  # seconds until the bull is under them


class TossEvent(BaseModel):
    """The bull has thrown a player to the side. way: where the bull runs."""

    type: Literal["toss"] = "toss"
    id: str
    way: tuple[float, float]
    position: Tile


class CallEvent(BaseModel):
    """The leader of the boars rears up and calls others to help."""

    type: Literal["call"] = "call"
    id: str


class StrengthEvent(BaseModel):
    """The leader of the boars became stronger, because more players fight with him, or weaker after the fight."""

    type: Literal["strength"] = "strength"
    id: str
    hp: int
    max_hp: int


class HuntEvent(BaseModel):
    """More players are waiting for a cyclops who is still in the sea, so he comes for them too."""

    type: Literal["hunt"] = "hunt"
    id: str
    came_for: set[str]


class SaidEvent(BaseModel):
    """A player wrote a message. It is sent to everyone, also to those who are in another place."""

    type: Literal["said"] = "said"
    id: str
    name: str
    text: str


class BlowEvent(BaseModel):
    """A player blows into the seashell."""

    type: Literal["blow"] = "blow"
    id: str


class HeaveEvent(BaseModel):
    """A player tries to lift the heavy stone."""

    type: Literal["heave"] = "heave"
    id: str


class LiftEvent(BaseModel):
    """A player lifts the heavy stone and takes the gift from under it."""

    type: Literal["lift"] = "lift"
    id: str


class ArmedEvent(BaseModel):
    """A player took the pitchfork."""

    type: Literal["armed"] = "armed"
    id: str


class RakeEvent(BaseModel):
    """A player rakes hay. Everyone sees the movement, but not how much is done."""

    type: Literal["rake"] = "rake"
    id: str
    pile: int


class GatherEvent(BaseModel):
    """A player takes a feather from the ground. Everyone has their own feathers."""

    type: Literal["gather"] = "gather"
    id: str
    feather: int


class WaxEvent(BaseModel):
    """A player takes wax from the hollow tree, and bees begin to chase them, see shared/bees.py."""

    type: Literal["wax"] = "wax"
    id: str


class StingEvent(BaseModel):
    """A bee has stung this player. How much HP is left comes in another message."""

    type: Literal["sting"] = "sting"
    id: str


class CalmEvent(BaseModel):
    """The bees do not chase this player any more."""

    type: Literal["calm"] = "calm"
    id: str


class PickEvent(BaseModel):
    """A player pulls out a vegetable. Everyone sees the movement; the garden is different for each."""

    type: Literal["pick"] = "pick"
    id: str
    vegetable: int


class LevelEvent(BaseModel):
    """A player reached a new level. Clients calculate the new strength themselves, see shared/units.py."""

    type: Literal["level"] = "level"
    id: str
    level: int
    hp: int


class HpEvent(BaseModel):
    """0 means the unit died."""

    type: Literal["hp"] = "hp"
    id: str
    hp: int

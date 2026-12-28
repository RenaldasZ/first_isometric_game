"""Connects the world to the network: passes on requests and tells everyone what happened."""
import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from litestar import Litestar, WebSocket
from pydantic import BaseModel

from server.herd import Herd
from server.invasion import Invasion
from server.messages import (
    AttackRequest, BlowRequest, CharacterInfo, CharactersEvent, CreateRequest, DeleteRequest,
    DriftRequest, EatRequest, HeaveRequest, HelloRequest, InitEvent, MoveEvent, MoveRequest, PickRequest, PlayRequest, ProgressEvent,
    RakeRequest, RefusedEvent, Request, TakeRequest, TalkRequest,
)
from server.storage import NameTaken, SavedCharacter, Storage, TooManyCharacters
from server.world import Unit, World
from shared.levels import level_of
from shared.quests import weapon_of

logger = logging.getLogger(__name__)

TICK = 0.05  # seconds


class Connection:
    """Sends messages to one client, in order, without making anyone else wait."""

    def __init__(self, socket: WebSocket, key: str) -> None:
        self.key = key  # whose characters this client may use
        self.unit: Unit | None = None  # None until a character is chosen
        self._socket = socket
        self._messages: asyncio.Queue[str] = asyncio.Queue()
        self._task = asyncio.create_task(self._run())

    def send(self, message: BaseModel) -> None:
        self.send_text(message.model_dump_json())

    def send_text(self, text: str) -> None:
        self._messages.put_nowait(text)

    def close(self) -> None:
        self._task.cancel()

    async def _run(self) -> None:
        try:
            while True:
                await self._socket.send_text(await self._messages.get())
        except Exception as error:
            # The disconnect hook removes the player.
            logger.warning("Could not send to a client: %s", error)


class Game:
    def __init__(self, storage: Storage, has_enemies: bool = True) -> None:
        self.storage = storage
        self.world = World()
        self.invasion = Invasion(self.world) if has_enemies else None
        self.herd = Herd(self.world) if has_enemies else None
        self.connections: dict[WebSocket, Connection] = {}

    def leave(self, socket: WebSocket) -> None:
        connection = self.connections.pop(socket, None)
        if not connection:
            return
        connection.close()
        if connection.unit:
            self.world.remove(connection.unit.id)
            self._send_events()
            logger.info("Player left: %s", connection.unit.profile.name)

    def handle(self, socket: WebSocket, request: Request) -> None:
        connection = self.connections.get(socket)
        if not connection:
            if isinstance(request, HelloRequest):
                self.connections[socket] = connection = Connection(socket, request.key)
                self._send_characters(connection)
        elif connection.unit:
            self._handle_player(connection, connection.unit, request)
        else:
            self._handle_menu(connection, request)
        self._send_events()

    # --- Before the game: choosing a character ---

    def _handle_menu(self, connection: Connection, request: Request) -> None:
        match request:
            case CreateRequest():
                try:
                    character = self.storage.create(connection.key, request.profile)
                except NameTaken:
                    connection.send(RefusedEvent(reason="name_taken"))
                except TooManyCharacters:
                    connection.send(RefusedEvent(reason="too_many"))
                else:
                    self._join(connection, character)
            case PlayRequest() | DeleteRequest():
                own = {c.id: c for c in self.storage.characters_of(connection.key)}
                character = own.get(request.character_id)
                if not character:
                    connection.send(RefusedEvent(reason="unknown"))
                elif character.id in self.world.units:
                    connection.send(RefusedEvent(reason="playing"))
                elif isinstance(request, PlayRequest):
                    self._join(connection, character)
                else:
                    self.storage.delete(connection.key, character.id)
                    self._send_characters(connection)

    def _send_characters(self, connection: Connection) -> None:
        connection.send(CharactersEvent(characters=[
            CharacterInfo(
                id=c.id, profile=c.profile, is_playing=c.id in self.world.units,
                weapon=weapon_of(c.quest, c.profile), level=level_of(c.xp),
            )
            for c in self.storage.characters_of(connection.key)
        ]))

    def _join(self, connection: Connection, character: SavedCharacter) -> None:
        unit = self.world.add_player(character.profile, character.id, character.quest, character.xp)
        self._send_events()  # tell the others before the new player starts to listen
        connection.unit = unit
        connection.send(InitEvent(
            client_id=unit.id, units={u.id: u.info() for u in self.world.units.values()},
            quest=unit.quest, xp=unit.xp,
        ))
        logger.info("Player joined: %s", character.profile.name)

    # --- In the game ---

    def _handle_player(self, connection: Connection, unit: Unit, request: Request) -> None:
        match request:
            case MoveRequest():
                # The sender always gets a reply, even when the move is refused: the client
                # counts replies to know when it can compare positions.
                if not self.world.move(unit, request.direction):
                    connection.send(
                        MoveEvent(id=unit.id, position=unit.position, direction=unit.direction)
                    )
            case AttackRequest():
                self.world.attack(unit, request.target_id, time.monotonic())
            case TalkRequest():
                if self.world.talk(unit):
                    self._save_progress(connection, unit)
            case TakeRequest():
                if self.world.take_pitchfork(unit):
                    self._save_progress(connection, unit)
            case PickRequest():
                if self.world.pick(unit, request.vegetable, time.monotonic()):
                    self._save_progress(connection, unit)
            case EatRequest():
                if self.world.eat(unit):
                    self._save_progress(connection, unit)
            case RakeRequest():
                if self.world.rake(unit, request.pile, time.monotonic()):
                    self._save_progress(connection, unit)
            case HeaveRequest():
                if self.world.heave(unit, time.monotonic()):
                    self._save_progress(connection, unit)
            case DriftRequest():
                if self.world.drift(unit):
                    self._save_progress(connection, unit)
            case BlowRequest():
                if self.invasion:
                    self.invasion.call(unit, time.monotonic())

    def _save_progress(self, connection: Connection, unit: Unit) -> None:
        self.storage.save_progress(unit.id, unit.quest, unit.xp)
        connection.send(ProgressEvent(quest=unit.quest, xp=unit.xp))

    @asynccontextmanager
    async def running(self, _app: Litestar) -> AsyncIterator[None]:
        """Keep the world's clock going while the server runs."""
        clock = asyncio.create_task(self._run_clock())
        try:
            yield
        finally:
            clock.cancel()

    def advance(self, now: float) -> None:
        """Everything that happens by itself."""
        self.world.tick(now)
        winners = self.invasion.think(now) if self.invasion else []
        winners += self.herd.think(now) if self.herd else []
        self._send_events()
        for connection in self.connections.values():
            if connection.unit and connection.unit in winners:
                self._save_progress(connection, connection.unit)

    async def _run_clock(self) -> None:
        while True:
            try:
                now = time.monotonic()
                self.advance(now)
            except Exception:
                logger.exception("Something went wrong in the world; it keeps running")
            await asyncio.sleep(TICK)

    def _send_events(self) -> None:
        for event in self.world.take_events():
            text = event.model_dump_json()  # once for everybody
            for connection in self.connections.values():
                if connection.unit:
                    connection.send_text(text)

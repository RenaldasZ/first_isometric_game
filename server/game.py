"""Connects the world to the network: passes on requests and tells everyone what happened."""
import asyncio
import logging
import time
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from litestar import Litestar, WebSocket
from pydantic import BaseModel

from server.attempts import Attempts
from server.bees import Bees
from server.bull import Bull
from server.flock import Flock
from server.herd import Herd
from server.homecoming import Homecoming
from server.invasion import Invasion
from server.messages import (
    AttackRequest, BlowRequest, ChangePasswordRequest, CharacterInfo, CharactersEvent, CreateRequest, DeleteRequest, DepartRequest,
    DiveRequest, DoorRequest, DriftRequest, EatRequest, GatherRequest, GoHomeRequest, HeardRequest, HeaveRequest, HelloRequest, InitEvent, LeadRequest, LeapRequest, MoveEvent, MoveRequest, NameRequest, PickRequest, PlayRequest,
    ProgressEvent, RakeRequest, RefusedEvent, RegisterRequest, Request, SaidEvent, SailRequest, SayRequest,
    SignedInEvent, SignedOutEvent, SignInRequest, SignOutRequest, SkillRequest, TakeRequest, TalkRequest, WaxRequest,
)
from server.minotaur import Minotaur
from server.pack import Pack
from server.passwords import hash_password, is_right_password
from server.storage import NameTaken, SavedCharacter, Storage, TooManyCharacters
from server.world import Unit, World
from shared.chat import WITHIN, Patience
from shared.levels import level_of
from shared.places import PLACES
from shared.profile import Profile
from shared.quests import Quest, weapon_of
from shared.world import PlaceName

logger = logging.getLogger(__name__)

TICK = 0.05  # seconds
# What there is only on the island: the pitchfork, vegetables, hay, the stone and the seashell.
IslandRequest = TakeRequest | PickRequest | RakeRequest | HeaveRequest | BlowRequest


class Connection:
    """Sends messages to one client, in order, without making anyone else wait."""

    def __init__(self, socket: WebSocket, hello: HelloRequest) -> None:
        self.key = hello.key
        self.old_key = hello.old_key
        self.address = socket.client.host if socket.client else ""
        self.account: str | None = None  # whose characters this client may use; None until signed in
        self.is_checking = False  # a password
        # A little less strict than the client, because messages do not travel equally fast.
        self.patience = Patience(WITHIN - 2)
        self.unit: Unit | None = None  # None until a character is chosen
        self.world: World | None = None  # where the unit is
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
        """has_enemies: False only in tests. Then there are no peaceful animals either."""
        self.storage = storage
        self.worlds = {name: World(place) for name, place in PLACES.items()}
        self.island = self.worlds["island"]
        self.invasion = Invasion(self.island) if has_enemies else None
        self.herd = Herd(self.island) if has_enemies else None
        self.pack = Pack(self.worlds["forest"]) if has_enemies else None
        self.flock = Flock(self.worlds["forest"]) if has_enemies else None
        self.homecoming = Homecoming(self.worlds["cave"]) if has_enemies else None
        self.bull = Bull(self.worlds["yard"]) if has_enemies else None
        self.minotaur = Minotaur(self.worlds["labyrinth"]) if has_enemies else None
        self.bees = Bees(self.worlds["forest"])
        self.connections: dict[WebSocket, Connection] = {}
        self.attempts = Attempts()
        # Checking a password is slow on purpose. In another thread, the world does not wait for it.
        self._checkers = ThreadPoolExecutor(max_workers=2)
        self._checks: set[asyncio.Task] = set()

    def leave(self, socket: WebSocket) -> None:
        connection = self.connections.pop(socket, None)
        if not connection:
            return
        connection.close()
        if connection.unit:
            connection.world.remove(connection.unit.id)
            self._send_events()
            logger.info("Player left: %s", connection.unit.profile.name)

    def handle(self, socket: WebSocket, request: Request) -> None:
        connection = self.connections.get(socket)
        if not connection:
            if isinstance(request, HelloRequest):
                self.connections[socket] = connection = Connection(socket, request)
                self._greet(connection)
        elif connection.unit:
            self._handle_player(connection, connection.unit, request)
        elif connection.is_checking:
            pass  # one thing at a time
        elif isinstance(request, ChangePasswordRequest if connection.account else SignInRequest | RegisterRequest):
            connection.is_checking = True
            task = asyncio.create_task(self._check(connection, request))
            self._checks.add(task)  # a task that nobody remembers can disappear before its end
            task.add_done_callback(self._checks.discard)
        elif connection.account:
            self._handle_menu(connection, request)
        self._send_events()

    # --- Accounts ---

    def _greet(self, connection: Connection) -> None:
        """Someone who has signed in before does not need the password."""
        connection.account = self.storage.account_of(connection.key) if connection.key else None
        if connection.account:
            self._send_characters(connection)
        else:
            old = self.storage.characters_of_old_key(connection.old_key) if connection.old_key else []
            connection.send(SignedOutEvent(old_characters=[c.profile.name for c in old]))

    async def _check(
        self, connection: Connection, request: SignInRequest | RegisterRequest | ChangePasswordRequest
    ) -> None:
        try:
            if not self.attempts.add(connection.address, time.monotonic()):
                connection.send(RefusedEvent(reason="too_often"))
            elif isinstance(request, RegisterRequest):
                await self._register(connection, request)
            elif isinstance(request, ChangePasswordRequest):
                await self._change_password(connection, request)
            else:
                await self._sign_in(connection, request)
        except Exception:
            logger.exception("Could not check an account")
            connection.send(RefusedEvent(reason="failed"))
        finally:
            connection.is_checking = False

    async def _register(self, connection: Connection, request: RegisterRequest) -> None:
        password = await self._work_aside(hash_password, request.password)
        try:
            account = self.storage.add_account(request.name, password, connection.old_key)
        except NameTaken:
            connection.send(RefusedEvent(reason="account_taken"))
        else:
            logger.info("New account: %s", request.name)
            self._welcome(connection, account, request.name)

    async def _sign_in(self, connection: Connection, request: SignInRequest) -> None:
        account = await self._find_account(connection, request.name, request.password)
        if account:
            self._welcome(connection, account, request.name)

    async def _change_password(self, connection: Connection, request: ChangePasswordRequest) -> None:
        account = await self._find_account(connection, request.name, request.old_password)
        if account and account != connection.account:
            connection.send(RefusedEvent(reason="wrong_password"))
        elif account:
            password = await self._work_aside(hash_password, request.password)
            self.storage.set_password(request.name, password)
            self._welcome(connection, account, request.name)

    async def _find_account(self, connection: Connection, name: str, password: str) -> str | None:
        """Refuses if the password is wrong."""
        account, saved = self.storage.find_account(name) or (None, None)
        if await self._work_aside(is_right_password, password, saved):
            self.attempts.forgive(connection.address)
            return account
        connection.send(RefusedEvent(reason="wrong_password"))
        return None

    async def _work_aside(self, work, *values):
        return await asyncio.get_running_loop().run_in_executor(self._checkers, work, *values)

    def _welcome(self, connection: Connection, account: str, name: str) -> None:
        connection.account = account
        connection.key = self.storage.make_key(account)
        connection.send(SignedInEvent(name=name, key=connection.key))
        self._send_characters(connection)

    # --- Before the game: choosing a character ---

    def _handle_menu(self, connection: Connection, request: Request) -> None:
        match request:
            case SignOutRequest():
                self.storage.delete_key(connection.key)
                connection.key = None
                self._greet(connection)
            case CreateRequest():
                try:
                    character = self.storage.create(connection.account, request.profile)
                except NameTaken:
                    connection.send(RefusedEvent(reason="name_taken"))
                except TooManyCharacters:
                    connection.send(RefusedEvent(reason="too_many"))
                else:
                    self._join(connection, character)
            case PlayRequest() | DeleteRequest():
                own = {c.id: c for c in self.storage.characters_of(connection.account)}
                character = own.get(request.character_id)
                if not character:
                    connection.send(RefusedEvent(reason="unknown"))
                elif self._is_playing(character.id):
                    connection.send(RefusedEvent(reason="playing"))
                elif isinstance(request, PlayRequest):
                    self._join(connection, character)
                else:
                    self.storage.delete(connection.account, character.id)
                    self._send_characters(connection)

    def _is_playing(self, character_id: str) -> bool:
        return any(character_id in world.units for world in self.worlds.values())

    def _send_characters(self, connection: Connection) -> None:
        connection.send(CharactersEvent(characters=[
            CharacterInfo(
                id=c.id, profile=c.profile, is_playing=self._is_playing(c.id),
                weapon=weapon_of(c.quest, c.profile), level=level_of(c.xp), place=c.quest.place,
            )
            for c in self.storage.characters_of(connection.account)
        ]))

    def _join(self, connection: Connection, character: SavedCharacter) -> None:
        self._put(connection, character.id, character.profile, character.quest, character.xp)
        logger.info("Player joined: %s", character.profile.name)

    def _put(
        self, connection: Connection, unit_id: str, profile: Profile, quest: Quest, xp: int, came_from: PlaceName | None = None,
    ) -> None:
        """Into the world where this player is now, and show it to them. came_from: on foot or through the water; None = they appear
        where everybody does.
        """
        connection.unit = connection.world = None
        world = self.worlds[quest.place]
        unit = world.add_player(profile, unit_id, quest, xp, world.place.way_from(came_from) if came_from else None)
        self._send_events()  # tell the others before the new player starts to listen
        connection.unit, connection.world = unit, world
        in_cave = self.homecoming is not None and world is self.homecoming.world
        in_labyrinth = self.minotaur is not None and world is self.minotaur.world
        connection.send(InitEvent(
            client_id=unit.id, units={u.id: u.info() for u in world.units.values()}, quest=quest, xp=xp,
            cave=self.homecoming.event(time.monotonic()) if in_cave else None,
            minotaur=self.minotaur.event(time.monotonic()) if in_labyrinth else None,
        ))

    # --- In the game ---

    def _handle_player(self, connection: Connection, unit: Unit, request: Request) -> None:
        world = connection.world
        match request:
            case _ if isinstance(request, IslandRequest) and world is not self.island:
                pass  # for example, someone in the forest stands on the same tile
            case MoveRequest():
                # The sender always gets a reply, even when the move is refused: the client
                # counts replies to know when it can compare positions.
                if not world.move(unit, request.direction):
                    connection.send(
                        MoveEvent(id=unit.id, position=unit.position, direction=unit.direction)
                    )
            case AttackRequest():
                world.attack(unit, request.target_id, time.monotonic())
            case SkillRequest():
                world.use_skill(unit, request.slot, request.way, time.monotonic())
            case TalkRequest():
                if world.talk(unit):
                    self._save_progress(connection, unit)
            case HeardRequest():
                if self.homecoming and world is self.homecoming.world:
                    self.homecoming.hear(unit)
            case LeapRequest():
                if self.bull and world is self.bull.world:
                    self.bull.leap(unit, time.monotonic())
                elif self.minotaur and world is self.minotaur.world:
                    self.minotaur.leap(unit, time.monotonic())
            case NameRequest():
                if self.minotaur and world is self.minotaur.world:
                    world.progressed += self.minotaur.call_by_name(unit, time.monotonic())
            case LeadRequest():
                if world.lead_out(unit):
                    self._move_over(connection, unit, came_from="throne")  # they come out through the door of the palace
            case GoHomeRequest():
                if world.go_home(unit):
                    self._move_over(connection, unit)
            case TakeRequest():
                if world.take_pitchfork(unit):
                    self._save_progress(connection, unit)
            case PickRequest():
                if world.pick(unit, request.vegetable, time.monotonic()):
                    self._save_progress(connection, unit)
            case GatherRequest():
                if world.gather(unit, request.feather, time.monotonic()):
                    self._save_progress(connection, unit)
            case WaxRequest():
                if world.take_wax(unit, time.monotonic()):
                    self._save_progress(connection, unit)
            case EatRequest():
                if world.eat(unit):
                    self._save_progress(connection, unit)
            case RakeRequest():
                if world.rake(unit, request.pile, time.monotonic()):
                    self._save_progress(connection, unit)
            case HeaveRequest():
                if world.heave(unit, time.monotonic()):
                    self._save_progress(connection, unit)
            case DriftRequest():
                if world.drift(unit):
                    self._move_over(connection, unit)
            case SailRequest():
                if world.sail(unit):
                    self._move_over(connection, unit)
            case DepartRequest():
                if world.depart(unit):
                    self._move_over(connection, unit)
            case DoorRequest():
                if world.pass_door(unit):
                    self._move_over(connection, unit, on_foot=True)
            case DiveRequest():
                if world.dive(unit):
                    self._move_over(connection, unit, on_foot=True)
            case SayRequest():
                if connection.patience.allows(time.monotonic()):
                    self._send_to_players(SaidEvent(id=unit.id, name=unit.profile.name, text=request.text))
            case BlowRequest():
                if self.invasion:
                    self.invasion.call(unit, time.monotonic())

    def _move_over(self, connection: Connection, unit: Unit, on_foot: bool = False, came_from: PlaceName | None = None) -> None:
        """The player has left one place and comes to another. on_foot: through a door or by diving, so they come in at that very place.

        came_from: the same, but through the door that leads to this place.
        """
        self.storage.save_progress(unit.id, unit.quest, unit.xp)
        self._put(connection, unit.id, unit.profile, unit.quest, unit.xp, connection.world.place.name if on_foot else came_from)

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
        for world in self.worlds.values():
            world.tick(now)
        winners = self.invasion.think(now) if self.invasion else []
        winners += self.herd.think(now) if self.herd else []
        winners += self.pack.think(now) if self.pack else []
        self.bees.think(now)
        if self.flock:
            self.flock.think(now)
        if self.bull:
            winners += self.bull.think(now)
        if self.minotaur:
            self.minotaur.think(now)
        winners += self.homecoming.think(now) if self.homecoming else []
        changed = list(winners)
        for world in self.worlds.values():
            changed += world.progressed
            world.progressed = []
        self._send_events()
        for connection in self.connections.values():
            if connection.unit and any(connection.unit is unit for unit in changed):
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
        """Everyone hears only about the place where they are."""
        for world in self.worlds.values():
            for event in world.take_events():
                self._send_to_players(event, world)

    def _send_to_players(self, event: BaseModel, world: World | None = None) -> None:
        """world: only to those who are there; None = to all of them."""
        text = event.model_dump_json()  # once for everybody
        for connection in self.connections.values():
            if connection.unit and world in (None, connection.world):
                connection.send_text(text)

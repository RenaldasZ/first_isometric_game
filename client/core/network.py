import ipaddress
import json
import logging
import queue
import threading
from dataclasses import asdict
from urllib.parse import urlsplit

import websocket

from client.core.key import SavedKeys, SignIn
from shared.profile import Profile
from shared.world import Direction

logger = logging.getLogger(__name__)

RECONNECT_DELAY = 2.0  # seconds
PING_EVERY, PING_TIMEOUT = 10, 5  # seconds; notices when the server is gone without a goodbye


def is_safe(url: str) -> bool:
    """Passwords may travel openly (ws) only at home. Over the internet the connection must be secret (wss)."""
    address = urlsplit(url)
    if address.scheme == "wss":
        return True
    host = address.hostname or ""
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:  # not numbers but a name; only computers at home have one without dots
        return "." not in host


class Network:
    """WebSocket client on a background thread. Reconnects until stopped."""

    def __init__(self, url: str, keys: SavedKeys) -> None:
        self.url = url
        self.character_id: str | None = None  # who to play again after a lost connection
        self.keys = keys
        self.is_connected = False
        self._messages: queue.Queue[dict] = queue.Queue()
        self._ws: websocket.WebSocketApp | None = None
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._ws:
            self._ws.close()
        if self._thread.is_alive():
            self._thread.join(timeout=1)

    def poll(self) -> list[dict]:
        """Return the messages received since the last call."""
        messages = []
        while True:
            try:
                messages.append(self._messages.get_nowait())
            except queue.Empty:
                return messages

    def send_sign_in(self, name: str, password: str) -> bool:
        return self._send({"type": "sign_in", "name": name, "password": password})

    def send_register(self, name: str, password: str) -> bool:
        return self._send({"type": "register", "name": name, "password": password})

    def send_change_password(self, old_password: str, password: str) -> bool:
        return self._send({
            "type": "change_password", "name": self.keys.sign_in.name,
            "old_password": old_password, "password": password,
        })

    def send_sign_out(self) -> bool:
        was_sent = self._send({"type": "sign_out"})
        if was_sent and self.keys.sign_in:
            self.keys.save(SignIn(self.keys.sign_in.name))
        return was_sent

    def send_create(self, profile: Profile) -> bool:
        return self._send({"type": "create", "profile": asdict(profile)})

    def send_play(self, character_id: str) -> bool:
        return self._send({"type": "play", "character_id": character_id})

    def send_delete(self, character_id: str) -> bool:
        return self._send({"type": "delete", "character_id": character_id})

    def send_move(self, direction: Direction) -> bool:
        return self._send({"type": "move", "direction": direction})

    def send_attack(self, target_id: str) -> bool:
        return self._send({"type": "attack", "target_id": target_id})

    def send_skill(self, slot: int, way: tuple[float, float]) -> bool:
        return self._send({"type": "skill", "slot": slot, "way": way})

    def send_leap(self) -> bool:
        return self._send({"type": "leap"})

    def send_name(self) -> bool:
        return self._send({"type": "name"})

    def send_lead(self) -> bool:
        return self._send({"type": "lead"})

    def send_go_home(self) -> bool:
        return self._send({"type": "go_home"})

    def send_talk(self) -> bool:
        return self._send({"type": "talk"})

    def send_take(self) -> bool:
        return self._send({"type": "take"})

    def send_rake(self, pile: int) -> bool:
        return self._send({"type": "rake", "pile": pile})

    def send_gather(self, feather: int) -> bool:
        return self._send({"type": "gather", "feather": feather})

    def send_wax(self) -> bool:
        return self._send({"type": "wax"})

    def send_pick(self, vegetable: int) -> bool:
        return self._send({"type": "pick", "vegetable": vegetable})

    def send_blow(self) -> bool:
        return self._send({"type": "blow"})

    def send_heave(self) -> bool:
        return self._send({"type": "heave"})

    def send_drift(self) -> bool:
        return self._send({"type": "drift"})

    def send_heard(self) -> bool:
        return self._send({"type": "heard"})

    def send_depart(self) -> bool:
        return self._send({"type": "depart"})

    def send_door(self) -> bool:
        return self._send({"type": "door"})

    def send_dive(self) -> bool:
        return self._send({"type": "dive"})

    def send_sail(self) -> bool:
        return self._send({"type": "sail"})

    def send_say(self, text: str) -> bool:
        return self._send({"type": "say", "text": text})

    def send_eat(self) -> bool:
        return self._send({"type": "eat"})

    def _send(self, request: dict) -> bool:
        """Returns False if the request could not be sent."""
        if not self.is_connected:
            return False
        try:
            self._ws.send(json.dumps(request))
        except (websocket.WebSocketException, OSError) as error:
            logger.warning("Could not send: %s", error)
            return False
        return True

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._ws = websocket.WebSocketApp(
                self.url,
                on_open=self._on_open,
                on_close=self._on_close,
                on_message=self._on_message,
                on_error=self._on_error,
            )
            self._ws.run_forever(ping_interval=PING_EVERY, ping_timeout=PING_TIMEOUT)
            self.is_connected = False
            self._stopping.wait(RECONNECT_DELAY)

    def _on_open(self, ws) -> None:
        logger.info("Connected to %s", self.url)
        sign_in = self.keys.sign_in
        ws.send(json.dumps(
            {"type": "hello", "key": sign_in.key if sign_in else None, "old_key": self.keys.old_key}
        ))
        self.is_connected = True
        if self.character_id:
            self.send_play(self.character_id)

    def _on_close(self, _ws, _code, _reason) -> None:
        logger.info("Disconnected")
        self.is_connected = False

    def _on_message(self, _ws, message: str) -> None:
        self._messages.put(json.loads(message))

    def _on_error(self, _ws, error: Exception) -> None:
        logger.error("WebSocket error: %s", error)

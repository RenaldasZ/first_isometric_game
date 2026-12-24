import json
import logging
import queue
import threading

import websocket

from shared.world import Direction

logger = logging.getLogger(__name__)

RECONNECT_DELAY = 2.0  # seconds


class Network:
    """WebSocket client on a background thread. Reconnects until stopped."""

    def __init__(self, url: str) -> None:
        self.url = url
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
        self._thread.join(timeout=1)

    def poll(self) -> list[dict]:
        """Return the messages received since the last call."""
        messages = []
        while True:
            try:
                messages.append(self._messages.get_nowait())
            except queue.Empty:
                return messages

    def send_move(self, direction: Direction) -> bool:
        """Send a move. Returns False if it could not be sent."""
        if not self.is_connected:
            return False
        try:
            self._ws.send(json.dumps({"move": direction}))
        except (websocket.WebSocketException, OSError) as error:
            logger.warning("Could not send move: %s", error)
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
            self._ws.run_forever()
            self.is_connected = False
            self._stopping.wait(RECONNECT_DELAY)

    def _on_open(self, _ws) -> None:
        logger.info("Connected to %s", self.url)
        self.is_connected = True

    def _on_close(self, _ws, _code, _reason) -> None:
        logger.info("Disconnected")
        self.is_connected = False

    def _on_message(self, _ws, message: str) -> None:
        self._messages.put(json.loads(message))

    def _on_error(self, _ws, error: Exception) -> None:
        logger.error("WebSocket error: %s", error)

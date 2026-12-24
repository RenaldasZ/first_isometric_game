from client.core.player import Player
from shared.world import Direction, neighbor


class GameState:
    """The client's copy of the world, kept in sync by server messages."""

    def __init__(self) -> None:
        self.client_id: str | None = None
        self.players: dict[str, Player] = {}
        self._unanswered_moves = 0

    @property
    def player(self) -> Player | None:
        """The local player, or None until the server has sent the initial state."""
        return self.players.get(self.client_id) if self.client_id else None

    def predict_move(self, direction: Direction) -> None:
        """Move the local player right away instead of waiting for the server's reply."""
        target = neighbor(self.player.tile, direction)
        if target:
            self.player.move_to(target, direction)
        self._unanswered_moves += 1

    def apply_message(self, message: dict) -> None:
        match message["type"]:
            case "init":
                self.client_id = message["client_id"]
                self.players = {
                    player_id: Player(tuple(info["position"]), info["direction"])
                    for player_id, info in message["players"].items()
                }
                self._unanswered_moves = 0
            case "player_join":
                self.players[message["id"]] = Player(
                    tuple(message["position"]), message["direction"]
                )
            case "player_leave":
                self.players.pop(message["id"], None)
            case "player_update":
                self._apply_update(message)

    def _apply_update(self, message: dict) -> None:
        player = self.players.get(message["id"])
        if player is None:
            return
        tile = tuple(message["position"])
        if player is self.player:
            self._unanswered_moves -= 1
            # Older replies describe where we were; only the latest one can prove us wrong.
            if self._unanswered_moves > 0 or tile == player.tile:
                return
            player.correct(tile, message["direction"])
        else:
            player.move_to(tile, message["direction"])

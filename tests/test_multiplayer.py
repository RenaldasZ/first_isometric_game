import unittest

from litestar.testing import TestClient

from client.core.state import GameState
from server.app import create_app
from shared.world import SPAWN_TILE


class ServerTest(unittest.TestCase):
    def test_join_move_and_leave_are_seen_by_other_player(self):
        with TestClient(create_app()) as client, client.websocket_connect("/") as first:
            first_id = first.receive_json()["client_id"]
            with client.websocket_connect("/") as second:
                init = second.receive_json()
                self.assertEqual(set(init["players"]), {first_id, init["client_id"]})
                self.assertEqual(first.receive_json()["type"], "player_join")

                second.send_json({"move": "right"})
                update = first.receive_json()
                self.assertEqual(update["id"], init["client_id"])
                self.assertEqual(update["position"], [SPAWN_TILE[0] + 1, SPAWN_TILE[1]])
            self.assertEqual(
                first.receive_json(), {"type": "player_leave", "id": init["client_id"]}
            )

    def test_invalid_messages_are_ignored_and_blocked_moves_are_answered(self):
        with TestClient(create_app()) as client, client.websocket_connect("/") as socket:
            socket.receive_json()
            for bad in ("not json", "[]", '{"move": "sideways"}'):
                socket.send_text(bad)
            for _ in range(SPAWN_TILE[0] + 1):
                socket.send_json({"move": "left"})
            positions = [socket.receive_json()["position"][0] for _ in range(SPAWN_TILE[0] + 1)]
            self.assertEqual(positions, [4, 3, 2, 1, 0, 0])


class ClientStateTest(unittest.TestCase):
    def setUp(self):
        self.state = GameState()
        me = {"position": [5, 5], "direction": "down"}
        self.state.apply_message({"type": "init", "client_id": "me", "players": {"me": me}})

    def reply(self, x, y):
        self.state.apply_message(
            {"type": "player_update", "id": "me", "position": [x, y], "direction": "right"}
        )

    def test_late_reply_does_not_pull_player_back(self):
        self.state.predict_move("right")
        self.state.predict_move("right")
        self.reply(6, 5)
        self.assertEqual(self.state.player.tile, (7, 5))

    def test_final_reply_corrects_wrong_prediction(self):
        self.state.predict_move("right")
        self.reply(5, 5)
        self.assertEqual(self.state.player.tile, (5, 5))


if __name__ == "__main__":
    unittest.main()

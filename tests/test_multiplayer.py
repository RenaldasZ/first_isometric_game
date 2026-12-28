import unittest

from litestar.testing import TestClient

from client.core.state import GameState
from server.app import create_app
from server.game import Game
from server.storage import Storage
from shared.quests import Quest
from shared.world import HAY_TILES, SPAWN_TILE, VEGETABLES


NEW_QUEST = {
    "stage": "new", "strokes": [0] * len(HAY_TILES), "picked": [False] * len(VEGETABLES), "has_food": False,
    "place": "island",
}


def peaceful_app():
    return create_app(Game(Storage(), has_enemies=False))


def hello(socket, person="someone"):
    """Sign in, the first time with a new account; returns the names of the characters and their ids."""
    account = {"name": person, "password": f"the password of {person}"}
    socket.send_json({"type": "hello"})
    assert socket.receive_json()["type"] == "signed_out"
    socket.send_json({"type": "register", **account})
    if socket.receive_json()["type"] == "refused":  # there is one already
        socket.send_json({"type": "sign_in", **account})
        assert socket.receive_json()["type"] == "signed_in"
    return {c["profile"]["name"]: c["id"] for c in socket.receive_json()["characters"]}


def create(socket, name="Testas", **choices):
    socket.send_json({"type": "create", "profile": {"name": name, **choices}})


def join(socket, name="Testas"):
    """Enter the game as a new person; returns the initial state."""
    hello(socket, name)
    create(socket, name)
    return socket.receive_json()


class ServerTest(unittest.TestCase):
    def test_join_move_and_leave_are_seen_by_other_player(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as first:
            first_id = join(first)["client_id"]
            with client.websocket_connect("/") as second:
                init = join(second, "Ąžuolas")
                self.assertEqual(set(init["units"]), {first_id, init["client_id"]})
                spawn = first.receive_json()
                self.assertEqual(spawn["type"], "spawn")
                self.assertEqual(spawn["profile"]["name"], "Ąžuolas")

                second.send_json({"type": "move", "direction": "right"})
                update = first.receive_json()
                self.assertEqual(update["id"], init["client_id"])
                x, y = spawn["position"]
                self.assertNotEqual((x, y), SPAWN_TILE)  # the first player stands there
                self.assertEqual(update["position"], [x + 1, y])
            self.assertEqual(first.receive_json(), {"type": "leave", "id": init["client_id"]})

    def test_invalid_messages_are_ignored_and_blocked_moves_are_answered(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as socket:
            join(socket)
            for bad in ("not json", "[]", '{"type": "move", "direction": "sideways"}'):
                socket.send_text(bad)
            for _ in range(SPAWN_TILE[0] + 1):
                socket.send_json({"type": "move", "direction": "left"})
            positions = [socket.receive_json()["position"][0] for _ in range(SPAWN_TILE[0] + 1)]
            self.assertEqual(positions, [4, 3, 2, 1, 0, 0])

    def test_nobody_joins_with_a_bad_name_or_unknown_looks(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as socket:
            create(socket, "Jonas")  # nothing happens before a hello
            self.assertEqual(hello(socket), {})
            socket.send_json({"type": "move", "direction": "right"})  # not in the game yet
            for bad in ("", "A", " Jonas", "Jo  nas", "<red>", "A" * 17, "7up"):
                create(socket, bad)
            create(socket, "Jonas", cloth="gold")
            create(socket, "Jonas", keepsake="anchor")
            init = socket.receive_json()  # the first answer is to the only good request
            me = init["units"][init["client_id"]]
            self.assertEqual((me["profile"]["keepsake"], me["hp"]), ("anchor", 120))

    def test_characters_are_remembered_and_can_be_deleted(self):
        with TestClient(peaceful_app()) as client:
            with client.websocket_connect("/") as socket:
                ona_id = join(socket, "Ona")["client_id"]
                with client.websocket_connect("/") as window:  # the same person, a second window
                    self.assertEqual(hello(window, "Ona"), {"Ona": ona_id})
                    for request in ("play", "delete"):
                        window.send_json({"type": request, "character_id": ona_id})
                        self.assertEqual(
                            window.receive_json(), {"type": "refused", "reason": "playing"}
                        )
            with client.websocket_connect("/") as stranger:
                self.assertEqual(hello(stranger, "a thief"), {})
                for request in ("play", "delete"):
                    stranger.send_json({"type": request, "character_id": ona_id})
                    self.assertEqual(
                        stranger.receive_json(), {"type": "refused", "reason": "unknown"}
                    )
            with client.websocket_connect("/") as socket:
                hello(socket, "Ona")
                socket.send_json({"type": "play", "character_id": ona_id})
                self.assertEqual(socket.receive_json()["client_id"], ona_id)
            with client.websocket_connect("/") as socket:
                hello(socket, "Ona")
                socket.send_json({"type": "delete", "character_id": ona_id})
                self.assertEqual(socket.receive_json()["characters"], [])


class ClientStateTest(unittest.TestCase):
    def setUp(self):
        self.state = GameState()
        me = {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": "pitchfork"}
        self.state.apply_message({"type": "init", "client_id": "me", "units": {"me": me}, "quest": NEW_QUEST, "xp": 0})

    def reply(self, x, y):
        self.state.apply_message(
            {"type": "move", "id": "me", "position": [x, y], "direction": "right"}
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

    def test_stray_replies_after_a_new_connection_do_no_harm(self):
        self.reply(5, 5)
        self.reply(5, 5)
        self.state.predict_move("right")
        self.state.predict_move("right")
        self.reply(6, 5)
        self.assertEqual(self.state.player.tile, (7, 5))

    def test_task_moves_forward_when_the_server_says_so(self):
        self.assertEqual(self.state.quest, Quest())
        self.state.apply_message({"type": "progress", "quest": {**NEW_QUEST, "stage": "raking"}, "xp": 60})
        self.assertTrue(self.state.quest.can_rake(0))

    def test_others_are_seen_raking(self):
        friend = {"kind": "player", "position": [22, 28], "direction": "up", "hp": 100, "weapon": None}
        self.state.apply_message({"type": "spawn", "id": "friend", **friend})
        self.state.apply_message({"type": "rake", "id": "friend", "pile": 0})
        unit = self.state.units["friend"]
        self.assertEqual((unit.strokes_made, unit.looks_toward), (1, (0, 1)))

    def test_others_are_seen_picking_vegetables(self):
        (x, y), _ = VEGETABLES[0]
        friend = {"kind": "player", "position": [x, y + 1], "direction": "down", "hp": 100, "weapon": None}
        self.state.apply_message({"type": "spawn", "id": "friend", **friend})
        self.state.apply_message({"type": "pick", "id": "friend", "vegetable": 0})
        unit = self.state.units["friend"]
        self.assertEqual((unit.picks_made, unit.looks_toward), (1, (0, -1)))

    def test_a_friend_takes_the_pitchfork(self):
        friend = {"kind": "player", "position": [24, 19], "direction": "up", "hp": 100}
        self.state.apply_message({"type": "spawn", "id": "friend", **friend, "weapon": None})
        self.assertFalse(self.state.units["friend"].is_armed)
        self.state.apply_message({"type": "armed", "id": "friend"})
        self.assertTrue(self.state.units["friend"].is_armed)

    def test_death_and_coming_back(self):
        self.state.apply_message({"type": "hp", "id": "me", "hp": 0})
        self.assertFalse(self.state.player.is_alive)
        self.state.apply_message({
            "type": "spawn", "id": "me", "kind": "player", "position": [5, 5],
            "direction": "down", "hp": 100, "weapon": "pitchfork",
        })
        self.assertTrue(self.state.player.is_alive)


if __name__ == "__main__":
    unittest.main()

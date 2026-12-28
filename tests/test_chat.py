import unittest
from unittest.mock import patch

from litestar.testing import TestClient

from client.core.state import GameState
from client.core.unit import LETTER_TIME, SPEECH_TIME
from shared.chat import MESSAGE_LENGTH, MOST, WITHIN, Patience, clean_message
from tests.test_multiplayer import NEW_QUEST, join, peaceful_app


class RulesTest(unittest.TestCase):
    def test_messages_are_cleaned(self):
        for text, clean in (
            ("  Labas,\n  Ąžuole! ", "Labas, Ąžuole!"), (" \t ", ""), ("a\x00b\u202ec", "abc"), ("<red>", "<red>"),
            ("a" * 200, "a" * MESSAGE_LENGTH),
        ):
            self.assertEqual(clean_message(text), clean)

    def test_nobody_writes_too_fast(self):
        patience = Patience()
        self.assertEqual([patience.allows(i / 10) for i in range(MOST + 1)], [True] * MOST + [False])
        self.assertTrue(patience.allows(WITHIN))
        self.assertFalse(patience.allows(WITHIN))


class ChatTest(unittest.TestCase):
    def test_everyone_in_the_game_gets_the_message(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as first:
            first_id = join(first, "Jonas")["client_id"]
            with client.websocket_connect("/") as second:
                join(second, "Ona")
                first.receive_json()  # she has joined
                for bad in ("", "   ", "a" * (MESSAGE_LENGTH + 1)):
                    first.send_json({"type": "say", "text": bad})
                first.send_json({"type": "say", "text": " Labas,  Ona!"})
                for socket in (first, second):
                    self.assertEqual(
                        socket.receive_json(), {"type": "said", "id": first_id, "name": "Jonas", "text": "Labas, Ona!"}
                    )

    def test_too_many_messages_are_not_passed_on(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as socket:
            join(socket)
            for i in range(MOST + 3):
                socket.send_json({"type": "say", "text": f"{i}"})
            socket.send_json({"type": "move", "direction": "left"})
            answers = [socket.receive_json()["type"] for _ in range(MOST + 1)]
            self.assertEqual(answers, ["said"] * MOST + ["move"])

    def test_the_client_shows_it_for_a_while(self):
        state = GameState()
        units = {
            i: {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": None,
                "profile": {"name": i}} for i in ("Jonas", "Ona")
        }
        state.apply_message({"type": "init", "client_id": "Jonas", "units": units, "quest": NEW_QUEST, "xp": 0})
        with patch("time.monotonic", return_value=100.0):
            state.apply_message({"type": "said", "id": "Ona", "name": "Ona", "text": "Labas"})
            state.apply_message({"type": "said", "id": "far away", "name": "Jonas", "text": "Labas"})
            self.assertEqual(state.units["Ona"].words, "Labas")
        with patch("time.monotonic", return_value=100.1 + SPEECH_TIME + 5 * LETTER_TIME):
            self.assertEqual(state.units["Ona"].words, "")
        self.assertEqual([(m.name, m.text, m.is_mine) for m in state.chat], [("Ona", "Labas", False), ("Jonas", "Labas", False)])


if __name__ == "__main__":
    unittest.main()

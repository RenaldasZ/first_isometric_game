import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from litestar.testing import TestClient

from server.app import create_app
from server.attempts import MOST, WITHIN, Attempts
from server.game import Game
from server.passwords import hash_password, is_right_password
from server.storage import MOST_KEYS, NameTaken, Storage, _hash
from shared.account import is_easy_password, is_good_password
from shared.profile import Profile
from tests.test_multiplayer import create, hello, peaceful_app

JONAS = {"name": "Jonas", "password": "labai slapta"}
OLD_KEY = "the key from before there were accounts"


class PasswordTest(unittest.TestCase):
    def test_only_the_right_password_fits(self):
        saved = hash_password("ąžuolas 1")
        self.assertNotIn("ąžuolas", saved)
        self.assertNotEqual(saved, hash_password("ąžuolas 1"))
        self.assertTrue(is_right_password("ąžuolas 1", saved))
        self.assertTrue(is_right_password("a\u0328z\u030cuolas 1", saved))  # the same letters, written differently
        self.assertFalse(is_right_password("Ąžuolas 1", saved))
        self.assertFalse(is_right_password("ąžuolas 1", None))

    def test_too_short_or_strange_passwords(self):
        for password, is_good in (("1234567", False), ("12345678", True), ("a" * 65, False), ("line\nline", False)):
            self.assertEqual(is_good_password(password), is_good, password)

    def test_passwords_that_are_easy_to_guess(self):
        for password in ("aaaaaaaa", "12121212", "jonas123", "2024JONAS", "Password1", "123456789", "slaptažodis"):
            self.assertTrue(is_easy_password(password, "Jonas"), password)
        for password in ("labai slapta", "jonas ir jūra", "19871203", "žuvis7lova"):
            self.assertFalse(is_easy_password(password, "Jonas"), password)


class AttemptsTest(unittest.TestCase):
    def test_too_many_attempts_have_to_wait(self):
        attempts = Attempts()
        self.assertTrue(all(attempts.add("a", 0) for _ in range(MOST)))
        self.assertFalse(attempts.add("a", 1))
        self.assertTrue(attempts.add("b", 1))
        self.assertTrue(attempts.add("a", WITHIN))

    def test_good_attempts_do_not_count(self):
        attempts = Attempts()
        for _ in range(MOST * 2):
            self.assertTrue(attempts.add("a", 0))
            attempts.forgive("a")


class SavedAccountTest(unittest.TestCase):
    def test_the_file_reveals_no_passwords_or_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.db"
            storage = Storage(str(path))
            account = storage.add_account("Jonas", hash_password("labai slapta"))
            key = storage.make_key(account)
            storage._database.close()
            self.assertNotIn(b"labai slapta", path.read_bytes())
            self.assertNotIn(key.encode(), path.read_bytes())
            storage = Storage(str(path))
            self.assertEqual(storage.account_of(key), account)
            storage._database.close()

    def test_a_new_password_ends_the_old_keys(self):
        storage = Storage()
        account = storage.add_account("Jonas", "old")
        other = storage.make_key(storage.add_account("Ona", "hers"))
        key = storage.make_key(account)
        storage.set_password("JONAS", "new")
        self.assertEqual(storage.find_account("jonas"), (account, "new"))
        self.assertIsNone(storage.account_of(key))
        self.assertIsNotNone(storage.account_of(other))

    def test_only_the_newest_computers_are_remembered(self):
        storage = Storage()
        account = storage.add_account("Jonas", "")
        other = storage.make_key(storage.add_account("Ona", ""))
        keys = [storage.make_key(account) for _ in range(MOST_KEYS + 1)]
        self.assertEqual([storage.account_of(key) for key in keys], [None] + [account] * MOST_KEYS)
        self.assertIsNotNone(storage.account_of(other))

    def test_only_a_successful_account_gets_the_old_characters(self):
        storage = Storage()
        jonas = storage.create(_hash(OLD_KEY), Profile("Jonas"))
        storage.add_account("Ona", "")
        with self.assertRaises(NameTaken):
            storage.add_account("ONA", "", OLD_KEY)
        self.assertEqual(storage.characters_of_old_key(OLD_KEY), [jonas])
        account = storage.add_account("Petras", "", OLD_KEY)
        self.assertEqual(storage.characters_of(account), [jonas])
        self.assertEqual(storage.characters_of(storage.add_account("Vagis", "", OLD_KEY)), [])


class SigningInTest(unittest.TestCase):
    def test_signing_in_out_and_coming_back(self):
        with TestClient(peaceful_app()) as client:
            with client.websocket_connect("/") as socket:
                socket.send_json({"type": "hello"})
                self.assertEqual(socket.receive_json(), {"type": "signed_out", "old_characters": []})
                create(socket, "Jonas")  # ignored: not signed in yet
                socket.send_json({"type": "register", **JONAS})
                signed_in = socket.receive_json()
                self.assertEqual((signed_in["type"], signed_in["name"]), ("signed_in", "Jonas"))
                self.assertEqual(socket.receive_json()["characters"], [])
            with client.websocket_connect("/") as socket:
                socket.send_json({"type": "hello", "key": signed_in["key"]})
                self.assertEqual(socket.receive_json()["type"], "characters")
                socket.send_json({"type": "sign_out"})
                self.assertEqual(socket.receive_json()["type"], "signed_out")
                for name, password in (("Jonas", "neteisingas"), ("Petras", "labai slapta")):
                    socket.send_json({"type": "sign_in", "name": name, "password": password})
                    self.assertEqual(socket.receive_json(), {"type": "refused", "reason": "wrong_password"})
                socket.send_json({"type": "register", "name": "JONAS", "password": "mano dabar"})
                self.assertEqual(socket.receive_json(), {"type": "refused", "reason": "account_taken"})
                socket.send_json({"type": "sign_in", **JONAS, "name": "jonas"})
                self.assertEqual(socket.receive_json()["type"], "signed_in")
            with client.websocket_connect("/") as socket:
                socket.send_json({"type": "hello", "key": signed_in["key"]})  # it ended with the signing out
                self.assertEqual(socket.receive_json()["type"], "signed_out")

    def test_old_characters_move_to_the_new_account(self):
        game = Game(Storage(), has_enemies=False)
        game.storage.create(_hash(OLD_KEY), Profile("Senis"))
        with TestClient(create_app(game)) as client:
            with client.websocket_connect("/") as socket:
                socket.send_json({"type": "hello", "old_key": OLD_KEY})
                self.assertEqual(socket.receive_json()["old_characters"], ["Senis"])
                socket.send_json({"type": "register", **JONAS})
                socket.receive_json()
                self.assertEqual(socket.receive_json()["characters"][0]["profile"]["name"], "Senis")
            with client.websocket_connect("/") as thief:
                thief.send_json({"type": "hello", "key": OLD_KEY, "old_key": OLD_KEY})
                self.assertEqual(thief.receive_json()["old_characters"], [])

    def test_changing_the_password(self):
        with TestClient(peaceful_app()) as client:
            with client.websocket_connect("/") as socket:
                hello(socket, "Ona")  # someone else, to whom nothing should happen
            with client.websocket_connect("/") as socket:
                socket.send_json({"type": "hello"})
                socket.receive_json()
                change = {"type": "change_password", **JONAS, "password": "dar slaptesnis"}
                socket.send_json({**change, "old_password": JONAS["password"]})  # ignored: not signed in
                socket.send_json({"type": "register", **JONAS})
                old_key = socket.receive_json()["key"]
                socket.receive_json()
                for wrong in (
                    {**change, "old_password": "neteisingas"},
                    {**change, "name": "Ona", "old_password": "the password of Ona"},  # not this account
                ):
                    socket.send_json(wrong)
                    self.assertEqual(socket.receive_json(), {"type": "refused", "reason": "wrong_password"})
                socket.send_json({**change, "old_password": JONAS["password"]})
                new_key = socket.receive_json()["key"]
                self.assertEqual(socket.receive_json()["type"], "characters")
            for key, answer in ((old_key, "signed_out"), (new_key, "characters")):
                with client.websocket_connect("/") as socket:
                    socket.send_json({"type": "hello", "key": key})
                    self.assertEqual(socket.receive_json()["type"], answer)
            with client.websocket_connect("/") as socket:
                hello(socket, "Ona")

    def test_a_failure_is_told_to_the_client(self):
        game = Game(Storage(), has_enemies=False)
        with TestClient(create_app(game)) as client, client.websocket_connect("/") as socket:
            socket.send_json({"type": "hello"})
            socket.receive_json()
            with patch.object(game.storage, "add_account", side_effect=OSError("the disk is full")):
                socket.send_json({"type": "register", **JONAS})
                self.assertEqual(socket.receive_json(), {"type": "refused", "reason": "failed"})
            socket.send_json({"type": "register", **JONAS})  # it is possible to try again
            self.assertEqual(socket.receive_json()["type"], "signed_in")

    def test_guessing_is_stopped(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as socket:
            hello(socket, "Ona")
            socket.send_json({"type": "sign_out"})
            socket.receive_json()
            answers = []
            for i in range(MOST + 1):
                socket.send_json({"type": "sign_in", "name": "Ona", "password": f"spėjimas {i}"})
                answers.append(socket.receive_json()["reason"])
            self.assertEqual(answers[0], "wrong_password")
            self.assertEqual(answers[-1], "too_often")

    def test_passwords_do_not_get_into_the_log(self):
        with TestClient(peaceful_app()) as client, client.websocket_connect("/") as socket:
            socket.send_json({"type": "hello"})
            socket.receive_json()
            with self.assertLogs(level="DEBUG") as log:
                socket.send_json({"type": "register", "name": "?", "password": "labai slapta"})
                socket.send_json({"type": "register", **JONAS})
                socket.receive_json()
            self.assertNotIn("slapta", str(log.output))


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from client.config import SERVER_URL
from client.core.key import SavedKeys, SignIn
from client.core.network import is_safe


class SavedKeysTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "new folder" / "player.json"

    def test_every_server_has_its_own_key(self):
        keys = SavedKeys(self.path, "ws://one/")
        self.assertIsNone(keys.sign_in)
        keys.save(SignIn("Ąžuolas", "secret"))
        self.assertEqual(SavedKeys(self.path, "ws://one/").sign_in, SignIn("Ąžuolas", "secret"))
        other = SavedKeys(self.path, "ws://two/")
        self.assertIsNone(other.sign_in)
        other.save(SignIn("Ona"))
        self.assertEqual(keys.sign_in, SignIn("Ąžuolas", "secret"))

    def test_a_broken_file_means_signing_in_again(self):
        self.path.parent.mkdir()
        self.path.write_text("{", encoding="utf-8")
        self.assertIsNone(SavedKeys(self.path, "ws://one/").sign_in)

    def test_the_key_from_before_the_accounts_is_found(self):
        self.assertIsNone(SavedKeys(self.path, SERVER_URL).old_key)
        self.path.parent.mkdir()
        self.path.with_suffix(".key").write_text("old secret\n", encoding="utf-8")
        self.assertEqual(SavedKeys(self.path, SERVER_URL).old_key, "old secret")
        self.assertIsNone(SavedKeys(self.path, "wss://stranger.com/").old_key)


class SafeAddressTest(unittest.TestCase):
    def test_passwords_travel_openly_only_at_home(self):
        for url, is_good in (
            (SERVER_URL, True), ("ws://localhost:8000/", True), ("ws://192.168.1.10:8000/", True),
            ("ws://kompiuteris:8000/", True), ("ws://8.8.8.8:8000/", False), ("ws://sala.lt/", False),
            ("wss://sala.lt/", True),
        ):
            self.assertEqual(is_safe(url), is_good, url)


if __name__ == "__main__":
    unittest.main()

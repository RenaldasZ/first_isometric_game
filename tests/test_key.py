import tempfile
import unittest
from pathlib import Path

from client.core.key import load_key


class KeyTest(unittest.TestCase):
    def test_the_key_is_made_once_and_stays_the_same(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new folder" / "player.key"
            key = load_key(path)
            self.assertGreaterEqual(len(key), 20)
            self.assertEqual(load_key(path), key)
            self.assertNotEqual(load_key(Path(folder) / "other.key"), key)

    def test_an_empty_file_gets_a_new_key(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "player.key"
            path.write_text("", encoding="utf-8")
            self.assertGreaterEqual(len(load_key(path)), 20)


if __name__ == "__main__":
    unittest.main()

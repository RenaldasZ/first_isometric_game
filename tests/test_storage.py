import tempfile
import unittest
from pathlib import Path

from server.storage import NameTaken, Storage, TooManyCharacters
from shared.profile import MAX_CHARACTERS, Profile


class StorageTest(unittest.TestCase):
    def test_characters_survive_a_restart_and_keys_are_not_in_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data" / "game.db"
            storage = Storage(str(path))
            jonas = storage.create("my key", Profile("Jonas", cloth="blue", keepsake="anchor"))
            storage._database.close()
            self.assertNotIn(b"my key", path.read_bytes())

            storage = Storage(str(path))
            self.assertEqual(storage.characters_of("my key"), [jonas])
            self.assertEqual(storage.characters_of("another key"), [])
            storage._database.close()

    def test_names_do_not_repeat_until_deleted(self):
        storage = Storage()
        first = storage.create("a", Profile("Ąžuolas"))
        with self.assertRaises(NameTaken):
            storage.create("b", Profile("ĄŽUOLAS"))
        storage.delete("b", first.id)  # not theirs
        self.assertEqual(len(storage.characters_of("a")), 1)
        storage.delete("a", first.id)
        storage.create("b", Profile("ĄŽUOLAS"))

    def test_a_person_has_a_limited_number_of_characters(self):
        storage = Storage()
        for i in range(MAX_CHARACTERS):
            storage.create("a", Profile(f"Jonas {i}"))
        with self.assertRaises(TooManyCharacters):
            storage.create("a", Profile("Dar vienas"))
        storage.create("b", Profile("Dar vienas"))

    def test_looks_that_no_longer_exist_do_not_lose_the_character(self):
        storage = Storage()
        storage.create("a", Profile("Jonas"))
        with storage._database:
            storage._database.execute("UPDATE characters SET profile = replace(profile, 'wool', 'silk')")
        self.assertEqual(storage.characters_of("a")[0].profile.name, "Jonas")


if __name__ == "__main__":
    unittest.main()

import sqlite3
import tempfile
import unittest
from pathlib import Path

from server.storage import NameTaken, Storage, TooManyCharacters, _hash
from shared.profile import MAX_CHARACTERS, Profile
from shared.quests import Quest


class StorageTest(unittest.TestCase):
    def test_characters_survive_a_restart_and_keys_are_not_in_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data" / "game.db"
            storage = Storage(str(path))
            jonas = storage.create("my key", Profile("Jonas", cloth="blue", keepsake="anchor"))
            ona = storage.create("my key", Profile("Ona", gender="female", hair_style="long"))
            storage._database.close()
            self.assertNotIn(b"my key", path.read_bytes())

            storage = Storage(str(path))
            self.assertEqual(storage.characters_of("my key"), [jonas, ona])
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

    def test_task_is_saved_and_old_files_still_work(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "game.db")
            old = sqlite3.connect(path)  # as it was before there were tasks
            with old:
                old.execute(
                    "CREATE TABLE characters (number INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,"
                    " owner TEXT NOT NULL, name TEXT NOT NULL UNIQUE, profile TEXT NOT NULL)"
                )
                old.execute(
                    "INSERT INTO characters (id, owner, name, profile) VALUES ('1', ?, 'jonas', ?)",
                    (_hash("a"), '{"name": "Jonas"}'),
                )
            old.close()

            storage = Storage(path)
            self.assertEqual(storage.characters_of("a")[0].quest, Quest())
            self.assertEqual(storage.characters_of("a")[0].profile.gender, "male")
            quest = Quest("raking").after_stroke(1)
            storage.save_progress("1", quest, 70)
            storage._database.close()
            storage = Storage(path)
            self.assertEqual(storage.characters_of("a")[0].quest, quest)
            storage._database.close()

    def test_task_from_before_the_vegetables_goes_on(self):
        storage = Storage()
        jonas = storage.create("a", Profile("Jonas"))
        with storage._database:
            storage._database.execute(
                "UPDATE characters SET quest = ?", ('{"stage": "raking", "strokes": [3, 1, 0, 0, 0]}',)
            )
        quest = storage.characters_of("a")[0].quest
        self.assertEqual(quest, Quest("raking", (3, 1, 0, 0, 0)))
        self.assertTrue(quest.has_pitchfork)
        storage.save_progress(jonas.id, Quest("picking", picked=(True,)), 0)
        self.assertEqual(storage.characters_of("a")[0].quest, Quest("picking"))

    def test_changed_number_of_piles_does_not_lose_the_character(self):
        storage = Storage()
        jonas = storage.create("a", Profile("Jonas"))
        storage.save_progress(jonas.id, Quest("done", (3, 3)), 0)
        self.assertEqual(storage.characters_of("a")[0].quest, Quest("done"))


if __name__ == "__main__":
    unittest.main()

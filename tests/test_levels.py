import sqlite3
import tempfile
import unittest
from pathlib import Path

from client.core.unit import Unit as SeenUnit
from server.messages import LevelEvent
from server.storage import Storage, _hash
from server.world import World
from shared.levels import (
    CYCLOPS_XP, DAMAGE_PER_LEVEL, HP_PER_LEVEL, MAX_LEVEL, PILE_XP, VEGETABLE_XP, level_of, level_progress, xp_for,
)
from shared.profile import Profile
from shared.quests import PICK_TIME, STROKE_TIME, STROKES_PER_PILE, Quest, picking_place
from shared.units import STATS
from shared.world import HAY_TILES, VEGETABLES


class LevelTest(unittest.TestCase):
    def setUp(self):
        self.world = World()
        self.player = self.world.add_player(Profile("Jonas"))

    def test_every_level_needs_more_than_the_last_one(self):
        self.assertEqual([xp_for(level) for level in (1, 2, 3, 4)], [0, 100, 300, 600])
        for level in range(1, MAX_LEVEL + 1):
            self.assertEqual(level_of(xp_for(level)), level)
        self.assertEqual(level_of(xp_for(2) - 1), 1)
        self.assertEqual(level_of(10 ** 6), MAX_LEVEL)
        self.assertEqual(level_progress(150), (50, 200))
        self.assertEqual(level_progress(10 ** 6), (0, 0))

    def test_a_new_level_makes_stronger_and_heals(self):
        self.world.set_hp(self.player, 10)
        self.world.give_xp(self.player, 99)
        self.assertEqual((self.player.level, self.player.hp), (1, 10))
        self.world.take_events()
        self.world.give_xp(self.player, 1)
        usual = STATS["player"]
        self.assertEqual(self.player.hp, usual.max_hp + HP_PER_LEVEL)
        self.assertEqual(self.player.stats.damage, tuple(d + DAMAGE_PER_LEVEL for d in usual.damage))
        self.assertEqual(
            self.world.take_events(), [LevelEvent(id=self.player.id, level=2, hp=self.player.hp)]
        )

    def test_the_dead_stay_dead_until_they_come_back(self):
        self.world.set_hp(self.player, 0)
        self.world.give_xp(self.player, 100)
        self.assertFalse(self.player.is_alive)
        self.player.respawn_at = 0
        self.world.tick(1)
        self.assertEqual(self.player.hp, STATS["player"].max_hp + HP_PER_LEVEL)

    def test_the_client_knows_the_same_strength(self):
        self.world.give_xp(self.player, 700)
        seen = SeenUnit((0, 0), profile=self.player.profile)
        seen.reach_level(self.player.level, self.player.hp)
        self.assertEqual(seen.stats, self.player.stats)

    def test_the_morning_work_gives_the_second_level(self):
        now = 100.0
        self.player.quest = Quest("picking")
        for vegetable in range(len(VEGETABLES)):
            now += PICK_TIME
            self.player.position = picking_place(vegetable)
            self.assertTrue(self.world.pick(self.player, vegetable, now))
        self.player.quest = Quest("raking")
        for pile, (x, y) in enumerate(HAY_TILES):
            self.player.position = (x, y - 1)
            for _ in range(STROKES_PER_PILE):
                now += PICK_TIME + STROKE_TIME
                self.assertTrue(self.world.rake(self.player, pile, now))
        self.assertEqual(self.player.xp, len(VEGETABLES) * VEGETABLE_XP + len(HAY_TILES) * PILE_XP)
        self.assertEqual(self.player.level, 2)


class SavedLevelTest(unittest.TestCase):
    def test_experience_is_saved(self):
        storage = Storage()
        jonas = storage.create("a", Profile("Jonas"))
        storage.save_progress(jonas.id, Quest("won"), 310)
        self.assertEqual(storage.characters_of("a")[0].xp, 310)

    def test_work_from_before_the_levels_is_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "game.db")
            old = sqlite3.connect(path)
            with old:
                old.execute(
                    "CREATE TABLE characters (number INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,"
                    " owner TEXT NOT NULL, name TEXT NOT NULL UNIQUE, profile TEXT NOT NULL,"
                    " quest TEXT NOT NULL DEFAULT '{}')"
                )
                for name, quest in (
                    ("jonas", '{"stage": "told", "strokes": [3, 3, 3, 3, 3]}'),
                    ("ona", '{"stage": "picking", "picked": [true, false, false, false, false, false]}'),
                ):
                    old.execute(
                        "INSERT INTO characters (id, owner, name, profile, quest) VALUES (?, ?, ?, ?, ?)",
                        (name, _hash("a"), name, '{"name": "%s"}' % name, quest),
                    )
            old.close()
            storage = Storage(path)
            morning = len(VEGETABLES) * VEGETABLE_XP + len(HAY_TILES) * PILE_XP
            self.assertEqual([c.xp for c in storage.characters_of("a")], [morning + CYCLOPS_XP, VEGETABLE_XP])
            storage._database.close()


if __name__ == "__main__":
    unittest.main()

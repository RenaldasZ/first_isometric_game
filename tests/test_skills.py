import unittest

from pydantic import ValidationError

from client.core.state import GameState
from server.messages import SkillEvent, SkillRequest
from server.storage import Storage
from server.world import Unit, World
from shared.forest import HERACLES_TILE, POST_TILE
from shared.places import FOREST
from shared.profile import Profile
from shared.quests import DRILLS, Quest
from shared.skills import SKILLS, skill_of
from shared.units import GIFTS

TOWARD = (1, 0)
KEEPSAKES = {weapon: keepsake for keepsake, weapon in GIFTS.items()}


class ShapeTest(unittest.TestCase):
    """Which places a strong blow reaches."""

    def test_a_thrust_goes_far_but_only_straight(self) -> None:
        thrust = SKILLS["trident"][0]
        self.assertTrue(thrust.can_hit((5, 5), TOWARD, (8, 5)))
        for missed in ((10, 5), (7, 7), (4, 5)):
            self.assertFalse(thrust.can_hit((5, 5), TOWARD, missed), missed)

    def test_a_sweep_hits_in_front_and_not_behind(self) -> None:
        sweep = SKILLS["trident"][1]
        for reached in ((7, 5), (5, 7), (5, 3), (7, 7)):
            self.assertTrue(sweep.can_hit((5, 5), TOWARD, reached), reached)
        self.assertFalse(sweep.can_hit((5, 5), TOWARD, (3, 5)))

    def test_the_whirl_hits_everyone_around(self) -> None:
        for x, y in ((6, 5), (4, 5), (5, 6), (5, 4), (4, 4)):
            self.assertTrue(SKILLS["swords"][1].can_hit((5, 5), TOWARD, (x, y)))

    def test_the_ground_splits_in_front_of_the_player(self) -> None:
        split = SKILLS["axe"][1]
        self.assertTrue(split.can_hit((5, 5), TOWARD, (8, 5)))
        self.assertFalse(split.can_hit((5, 5), TOWARD, (3, 5)))

    def test_every_blow_ends_before_it_can_be_used_again(self) -> None:
        for skills in SKILLS.values():
            for skill in skills:
                self.assertLess(max(skill.hits_at), skill.time)
                self.assertLess(skill.time, skill.pause)
        self.assertIsNone(skill_of(None, 0))
        self.assertIsNone(skill_of("pitchfork", 0))


class FightTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(FOREST)
        self.player = self.add_player("trident")
        self.now = 100.0

    def add_player(self, weapon, lesson="learned"):
        stage = "done" if weapon == "pitchfork" else "returned"
        quest = Quest(stage, place="forest", has_met_heracles=True, lesson=lesson)
        profile = Profile("Testas", keepsake=KEEPSAKES.get(weapon, "shell"))
        player = self.world.add_player(profile, quest=quest)
        self.assertEqual(player.weapon, weapon)
        player.position = (20, 20)
        return player

    def add_boar(self, x, y):
        return self.world.add(Unit("boar", home=(x, y), respawn_time=1e9))

    def run_time(self, seconds) -> None:
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)

    def use(self, slot=0, way=TOWARD, player=None) -> bool:
        return self.world.use_skill(player or self.player, slot, way, self.now)

    def test_only_a_pupil_of_heracles_with_a_real_weapon_can_do_it(self) -> None:
        self.assertFalse(self.use(player=self.add_player("trident", lesson="none")))
        self.assertFalse(self.use(player=self.add_player("pitchfork")))
        self.assertTrue(self.use(player=self.add_player("trident", lesson="practice")))

    def test_one_blow_hurts_several_enemies_when_it_lands(self) -> None:
        near = [self.add_boar(22, 20), self.add_boar(20, 22)]
        behind = self.add_boar(18, 20)
        self.assertTrue(self.use(1))
        self.run_time(0.5)
        self.assertTrue(all(boar.hp == boar.stats.max_hp for boar in near))
        self.run_time(0.2)
        self.assertTrue(all(boar.hp < boar.stats.max_hp for boar in near))
        self.assertEqual(behind.hp, behind.stats.max_hp)

    def test_players_are_not_hurt(self) -> None:
        friend = self.add_player("axe")
        friend.position = (21, 20)
        self.use()
        self.run_time(1)
        self.assertEqual(friend.hp, friend.stats.max_hp)

    def test_swords_hit_twice(self) -> None:
        dancer, boar = self.add_player("swords"), self.add_boar(21, 20)
        boar.hp = 10 ** 6
        self.use(player=dancer)
        self.run_time(0.5)
        after_first = boar.hp
        self.run_time(0.5)
        self.assertLess(after_first, 10 ** 6)
        self.assertLess(boar.hp, after_first)

    def test_hands_are_busy_and_each_blow_has_its_own_pause(self) -> None:
        first, second = SKILLS["trident"]
        self.assertTrue(self.use(0))
        self.assertFalse(self.use(1))
        self.run_time(first.time + 0.1)
        self.assertFalse(self.use(0))
        self.assertTrue(self.use(1))
        self.run_time(first.pause - first.time)
        self.assertTrue(self.use(0))

    def test_the_dead_do_not_finish_their_blow(self) -> None:
        boar = self.add_boar(21, 20)
        self.use()
        self.world._wound(self.player, boar, self.player.hp, self.now)
        self.run_time(1)
        self.assertEqual(boar.hp, boar.stats.max_hp)
        self.assertFalse(self.use())

    def test_everyone_sees_it(self) -> None:
        self.world.events.clear()
        self.use(1, (0, -1))
        self.assertIn(SkillEvent(id=self.player.id, slot=1, way=(0, -1)), self.world.events)

    def test_the_client_shows_the_blows_of_others(self) -> None:
        state = GameState()
        unit = {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": "axe"}
        quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False}
        units = {"me": unit, "friend": unit}
        state.apply_message({"type": "init", "client_id": "me", "units": units, "quest": quest, "xp": 0})
        for who in ("me", "friend"):
            state.apply_message(SkillEvent(id=who, slot=1, way=(0, -1)).model_dump())
        self.assertEqual((state.units["friend"].skills_made, state.units["friend"].skill_slot), (1, 1))
        self.assertEqual(state.units["me"].skills_made, 0)  # already shown when the key was pressed

    def test_a_blow_needs_a_direction(self) -> None:
        for way in ((0, 0), (float("inf"), 1), (float("nan"), 0)):
            with self.assertRaises(ValidationError):
                SkillRequest(type="skill", slot=0, way=way)
        with self.assertRaises(ValidationError):
            SkillRequest(type="skill", slot=3, way=(1, 0))


class LessonTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world, self.now = World(FOREST), 100.0
        self.meet("shell")

    def meet(self, keepsake) -> None:
        quest = Quest("returned", place="forest", has_met_heracles=True)
        self.pupil = self.world.add_player(Profile("Testas", keepsake=keepsake), quest=quest)
        self.pupil.position = (HERACLES_TILE[0] - 1, HERACLES_TILE[1])
        self.assertTrue(self.world.talk(self.pupil))

    def strike_post(self, slot, way=(1, 0)) -> None:
        self.pupil.position = (POST_TILE[0] - 1, POST_TILE[1])
        self.assertTrue(self.world.use_skill(self.pupil, slot, way, self.now))
        for _ in range(100):
            self.now += 0.1
            self.world.tick(self.now)

    def test_the_whole_lesson(self) -> None:
        self.assertEqual(self.pupil.quest.lesson, "practice")
        self.world.talk(self.pupil)
        self.assertEqual(self.pupil.quest.lesson, "practice")  # not yet
        beside_him = self.pupil.position
        for _ in range(DRILLS + 1):  # one more than needed does no harm
            for slot in (0, 1):
                self.strike_post(slot)
        self.assertEqual(self.pupil.quest.drills, (DRILLS, DRILLS))
        self.pupil.position = beside_him
        self.world.talk(self.pupil)
        self.assertEqual(self.pupil.quest.lesson, "learned")

    def test_a_miss_does_not_count_and_two_hits_are_one_drill(self) -> None:
        self.meet(KEEPSAKES["swords"])
        self.strike_post(0, (-1, 0))
        self.assertEqual(self.pupil.quest.drills, (0, 0))
        self.strike_post(0)
        self.assertEqual(self.pupil.quest.drills, (1, 0))
        self.assertEqual([unit.id for unit in self.world.progressed], [self.pupil.id])

    def test_progress_is_remembered(self) -> None:
        quest = Quest("returned", place="forest", has_met_heracles=True, lesson="practice", drills=(2, 1))
        storage = Storage()
        character = storage.create("an account", Profile("Jonas"))
        storage.save_progress(character.id, quest, 5)
        self.assertEqual(storage.characters_of("an account")[0].quest, quest)

    def test_the_client_knows_about_it(self) -> None:
        state = GameState()
        me = {"kind": "player", "position": [5, 5], "direction": "down", "hp": 100, "weapon": "axe"}
        quest = {"stage": "returned", "strokes": [], "picked": [], "has_food": False, "lesson": "practice", "drills": [1, 3]}
        state.apply_message({"type": "init", "client_id": "me", "units": {"me": me}, "quest": quest, "xp": 0})
        self.assertEqual(state.quest.drills, (1, 3))
        self.assertTrue(state.quest.knows_skills)


if __name__ == "__main__":
    unittest.main()

import unittest

from client.core.state import GameState
from client.story.conversations import AITHRA_TASK
from client.story.tasks import task_text, task_title
from server.enemy import add_cyclops
from server.messages import HeaveEvent, LiftEvent
from server.world import World
from shared.profile import Profile
from shared.levels import xp_for
from shared.quests import HEAVE_TIME, LIFT_LEVEL, LIFT_TIME, Quest
from shared.units import GIFTS, WEAPON_BONUSES, stats_of
from shared.world import AITHRA_TILE, BLOCKED_TILES, FREE_TILES, HEAVE_TILE, SPAWN_TILE, STONE, tiles_of
from shared.pathfinding import find_path


class StoneTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World()
        self.player = self.world.add_player(Profile("Jonas"), quest=Quest("told", has_food=True))
        self.player.position = HEAVE_TILE
        self.world.take_events()

    def test_the_place_in_front_of_it_can_be_reached(self) -> None:
        self.assertTrue(tiles_of(STONE) <= BLOCKED_TILES)
        self.assertIn(HEAVE_TILE, FREE_TILES)
        self.assertIn((HEAVE_TILE[0], HEAVE_TILE[1] - 1), tiles_of(STONE))
        self.assertTrue(find_path(SPAWN_TILE, HEAVE_TILE))

    def test_the_story_goes_on_after_the_first_attempt(self) -> None:
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertEqual(self.world.take_events(), [HeaveEvent(id=self.player.id)])
        self.assertEqual(self.player.quest.stage, "tried")
        self.player.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest, Quest("growing", has_food=True))
        self.player.position = HEAVE_TILE
        self.assertTrue(self.world.heave(self.player, 200))  # again, but it is still too heavy
        self.assertEqual(self.player.quest.stage, "growing")

    def test_when_nobody_can_lift_it(self) -> None:
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertFalse(self.world.heave(self.player, 100 + HEAVE_TIME / 2))  # the hands are still busy
        self.player.position = (HEAVE_TILE[0] + 1, HEAVE_TILE[1])
        self.assertFalse(self.world.heave(self.player, 200))
        self.player.position = HEAVE_TILE
        for stage in ("new", "raking", "done", "won"):  # Aithra has not told about it yet
            self.player.quest = Quest(stage)
            self.assertFalse(self.world.heave(self.player, 300), stage)

    def grow(self, level=LIFT_LEVEL) -> None:
        self.player.xp = xp_for(level)
        self.player.quest = Quest("growing", has_food=True)
        self.player.learn_strength()

    def test_only_the_strong_lift_it(self) -> None:
        self.grow(LIFT_LEVEL - 1)
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertEqual((self.player.quest.stage, self.player.weapon), ("growing", "pitchfork"))
        self.grow()
        before = self.player.stats
        self.world.take_events()
        self.assertTrue(self.world.heave(self.player, 200))
        self.assertEqual(self.world.take_events(), [LiftEvent(id=self.player.id)])
        self.assertEqual((self.player.quest.stage, self.player.weapon), ("lifted", "trident"))
        self.assertEqual(self.player.stats.damage, (22, 28))
        self.assertGreater(self.player.stats.reach, before.reach)
        self.assertEqual(self.player.stats.max_hp, before.max_hp)
        self.assertFalse(self.world.heave(self.player, 300))  # the gift is only one

    def test_the_first_attempt_fails_even_for_the_strong(self) -> None:
        self.player.xp = xp_for(LIFT_LEVEL + 3)
        self.assertTrue(self.world.heave(self.player, 100))
        self.assertEqual(self.player.quest.stage, "tried")

    def test_the_trident_reaches_farther_but_not_while_lifting(self) -> None:
        self.grow()
        cyclops = add_cyclops(self.world).unit
        x, y = HEAVE_TILE
        cyclops.position = (x + 2, y + 2)
        self.assertFalse(self.world.attack(self.player, cyclops.id, 100))  # too far for a pitchfork
        self.world.heave(self.player, 100)
        self.assertFalse(self.world.attack(self.player, cyclops.id, 100 + LIFT_TIME / 2))
        self.assertTrue(self.world.attack(self.player, cyclops.id, 100 + LIFT_TIME))

    def test_aithra_sees_the_gift(self) -> None:
        self.grow()
        self.world.heave(self.player, 100)
        self.player.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest, Quest("gifted", has_food=True))
        self.assertTrue(self.player.quest.meets_boars and self.player.quest.can_call_cyclops)
        self.assertEqual(self.player.weapon, "trident")

    def test_every_keepsake_has_a_gift(self) -> None:
        for keepsake, weapon in GIFTS.items():
            self.assertIn(weapon, WEAPON_BONUSES)
            profile = Profile("Ona", keepsake=keepsake)
            self.assertGreater(
                stats_of("player", profile, 4, weapon).damage, stats_of("player", profile, 4, "pitchfork").damage
            )

    def test_others_see_the_new_weapon(self) -> None:
        state = GameState()
        info = self.player.info().model_dump()
        state.units = {"x": state._make_unit(info)}
        state.apply_message({"type": "lift", "id": "x"})
        unit = state.units["x"]
        self.assertEqual((unit.weapon, unit.lifts_made, unit.stats.reach), ("trident", 1, 2.9))
        unit.reach_level(5, 100)
        self.assertEqual(unit.stats.damage, (24, 30))

    def test_the_shell_and_the_pitchfork_are_not_lost(self) -> None:
        for stage in ("told", "tried", "growing", "lifted", "gifted"):
            self.assertTrue(Quest(stage).can_call_cyclops and Quest(stage).has_pitchfork, stage)

    def test_every_stage_has_words(self) -> None:
        for stage in ("told", "tried", "lifted"):
            self.assertIn(stage, AITHRA_TASK)
        for stage in ("told", "tried", "growing", "lifted", "gifted"):
            self.assertTrue(task_text(Quest(stage), 3, False, False) and task_title(Quest(stage), False))
            self.assertIn("ciklopą", task_text(Quest(stage), 3, True, True))


if __name__ == "__main__":
    unittest.main()

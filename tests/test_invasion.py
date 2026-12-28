import unittest
from math import inf
from unittest.mock import Mock

from server.enemy import CYCLOPS_HOME, FAR_IN_THE_SEA, LANDING_TILE, SEA_TILE
from server.game import Connection, Game
from server.invasion import BODY_TIME, CALLED_TIME, QUIET_TIME, Invasion
from server.messages import BlowEvent, HuntEvent, LeaveEvent, MoveEvent, ProgressEvent, RoarEvent, SlamEvent, SpawnEvent
from server.storage import Storage
from server.world import World
from shared.levels import CYCLOPS_XP, FAIR_SHARE, xp_for_fight
from shared.profile import Profile
from shared.quests import Quest
from shared.units import (
    HP_FOR_EACH_HELPER, RAGE_PAUSE, ROAR_TIME, SLAM_DAMAGE, SLAM_DELAY, SLAM_REACH, distance, stats_of,
)
from shared.world import AITHRA_TILE, SHELL_TILE

WALK_TIME = 16  # seconds, enough to come from the sea to his place


class InvasionTest(unittest.TestCase):
    def setUp(self):
        self.world = World()
        self.invasion = Invasion(self.world)
        self.player = self.add("Jonas", "done")
        self.now = 100.0
        self.winners = []

    def add(self, name, stage):
        player = self.world.add_player(Profile(name), quest=Quest(stage))
        player.position = (30, 30)  # far from the fight
        return player

    @property
    def cyclops(self):
        return self.invasion.enemy.unit if self.invasion.enemy else None

    def run_time(self, seconds):
        for _ in range(round(seconds / 0.05)):
            self.now += 0.05
            self.world.tick(self.now)
            self.winners += self.invasion.think(self.now)

    def wound(self, player, hp_left):
        """The player hits the cyclops, who then has this much HP left."""
        x, y = self.cyclops.position
        player.position = (x + 1, y)
        self.world.set_hp(self.cyclops, hp_left)
        self.now += 1
        self.assertTrue(self.world.attack(player, self.cyclops.id, self.now))
        self.now += 0.3
        self.world.tick(self.now)  # he has no time to step aside
        player.position = (30, 30)
        self.run_time(0.05)

    def test_he_comes_only_after_the_morning_work(self):
        self.player.quest = Quest("raked")
        self.run_time(QUIET_TIME * 3)
        self.assertIsNone(self.cyclops)
        self.player.quest = Quest("done")
        self.run_time(QUIET_TIME - 1)
        self.assertIsNone(self.cyclops)
        self.run_time(1.2)
        self.assertEqual(self.cyclops.position[0], SEA_TILE[0])

    def test_he_walks_out_of_the_sea_one_tile_at_a_time(self):
        self.world.take_events()
        self.run_time(QUIET_TIME + WALK_TIME)
        events = [e for e in self.world.take_events() if isinstance(e, (SpawnEvent, MoveEvent))]
        self.assertEqual(events[0].position, SEA_TILE)
        path = [e.position for e in events]
        self.assertIn(LANDING_TILE, path)
        for before, after in zip(path, path[1:]):
            self.assertLess(distance(before, after), 1.5)
        self.assertLessEqual(distance(self.cyclops.position, CYCLOPS_HOME), 3)

    def test_who_wounded_him_wins_and_the_other_gets_another_one(self):
        late, helper = self.add("Ona", "done"), self.add("Petras", "raking")
        self.run_time(QUIET_TIME + WALK_TIME)
        first_id = self.cyclops.id
        self.wound(helper, 100)
        self.wound(self.player, 100)
        self.wound(helper, 1)  # the last blow can be of someone else
        self.assertFalse(self.cyclops.is_alive)
        self.assertEqual(self.winners, [self.player, helper])
        self.assertEqual([p.quest.stage for p in (self.player, late, helper)], ["won", "done", "raking"])
        self.run_time(BODY_TIME + QUIET_TIME + 0.5)
        self.assertNotEqual(self.cyclops.id, first_id)
        self.assertNotIn(first_id, self.world.units)

    def test_one_blow_gives_only_a_part_of_the_experience(self):
        friend = self.add("Ona", "done")
        self.run_time(QUIET_TIME + WALK_TIME)
        fallen = self.cyclops
        self.wound(friend, 200)
        damage = 200 - fallen.hp
        self.assertEqual(fallen.lost_to, {friend.id: damage})
        while fallen.hp > 20:
            self.wound(self.player, fallen.hp)
        self.wound(self.player, 1)
        self.assertEqual(self.player.xp, CYCLOPS_XP)
        self.assertEqual(friend.xp, xp_for_fight(damage, fallen.stats.max_hp))
        self.assertLess(friend.xp, CYCLOPS_XP / 2)
        self.assertEqual(friend.quest.stage, "won")  # the story goes on for both

    def test_a_short_rest_does_not_take_away_the_experience(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        self.wound(self.player, 200)
        damage = 200 - self.cyclops.hp
        self.run_time(6)  # far away, so the cyclops goes home
        self.assertFalse(self.cyclops.hit_by)
        self.assertEqual(self.cyclops.lost_to, {self.player.id: damage})
        self.run_time(60)  # now he is healthy again
        self.assertEqual(self.cyclops.hp, self.cyclops.stats.max_hp)
        self.assertFalse(self.cyclops.lost_to)

    def test_fair_share(self):
        self.assertEqual(xp_for_fight(round(360 * FAIR_SHARE), 360), CYCLOPS_XP)
        self.assertEqual(xp_for_fight(360, 360), CYCLOPS_XP)
        self.assertEqual(xp_for_fight(18, 360), CYCLOPS_XP // 2)
        self.assertEqual(xp_for_fight(0, 360), 1)

    def test_a_player_who_died_in_the_fight_also_wins(self):
        friend = self.add("Ona", "done")
        self.run_time(QUIET_TIME + WALK_TIME)
        self.wound(self.player, 100)
        self.world.set_hp(self.player, 0)
        self.wound(friend, 1)
        self.assertEqual({p.quest.stage for p in (self.player, friend)}, {"won"})

    def test_he_leaves_others_in_peace(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        worker = self.add("Petras", "raking")
        x, y = self.cyclops.position
        worker.position = (x + 1, y)
        self.run_time(5)
        self.assertEqual(worker.hp, worker.stats.max_hp)
        self.wound(worker, 100)
        worker.position = tuple(self.cyclops.position)
        self.run_time(5)
        self.assertLess(worker.hp, worker.stats.max_hp)

    def test_he_strikes_those_who_wait_on_the_beach(self):
        self.player.position = (LANDING_TILE[0] + 1, LANDING_TILE[1])
        self.run_time(QUIET_TIME + WALK_TIME)
        self.assertLess(self.player.hp, self.player.stats.max_hp)

    def test_he_goes_back_into_the_sea_when_nobody_needs_him(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        cyclops_id = self.cyclops.id
        self.world.remove(self.player.id)
        self.world.take_events()
        self.run_time(WALK_TIME)
        self.assertIsNone(self.cyclops)
        self.assertIn(LeaveEvent(id=cyclops_id), self.world.take_events())

    def test_he_turns_back_if_the_same_player_returns(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        cyclops_id = self.cyclops.id
        self.world.remove(self.player.id)
        self.run_time(7)
        self.assertLess(self.cyclops.position[1], LANDING_TILE[1])
        self.world.add(self.player)
        self.run_time(WALK_TIME)
        self.assertEqual(self.cyclops.id, cyclops_id)
        self.assertLessEqual(distance(self.cyclops.position, CYCLOPS_HOME), 3)

    def test_aithra_gives_no_new_food_during_the_attack(self):
        self.player.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
        self.run_time(QUIET_TIME + 1)
        self.assertFalse(self.world.talk(self.player))
        self.assertFalse(self.player.quest.has_food)
        self.world.set_hp(self.cyclops, 0)
        self.assertTrue(self.world.talk(self.player))
        self.assertTrue(self.player.quest.has_food)

    def test_aithra_feeds_those_he_did_not_come_for(self):
        self.run_time(QUIET_TIME + 1)
        for stage in ("raking", "told"):
            other = self.add(stage, stage)
            other.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
            self.assertTrue(self.world.talk(other))
            self.assertTrue(other.quest.has_food)

    def test_a_newcomer_sees_his_own_one_come_when_the_first_has_nothing_to_do(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        first_id = self.cyclops.id
        late = self.add("Ona", "done")
        self.assertFalse(self.world.is_hunted(late))
        self.world.take_events()
        while self.cyclops and self.cyclops.id == first_id and self.now < 200:
            self.run_time(0.05)
        self.assertIsNone(self.cyclops)
        self.assertIn(LeaveEvent(id=first_id), self.world.take_events())
        self.run_time(QUIET_TIME + 0.1)
        self.assertEqual(self.cyclops.came_for, {late.id, self.player.id})
        self.assertLessEqual(self.cyclops.position[1], FAR_IN_THE_SEA)

    def test_a_newcomer_does_not_interrupt_a_fight_and_may_help(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        first_id = self.cyclops.id
        self.wound(self.player, 100)
        late = self.add("Ona", "done")
        for _ in range(20):
            x, y = self.cyclops.position
            self.player.position, self.player.hp = (x + 1, y), 100
            late.position = (x - 1, y)
            self.run_time(0.5)
        self.assertEqual(self.cyclops.id, first_id)
        self.cyclops.lost_to[late.id] = 40  # a few more blows
        self.wound(late, 100)
        self.wound(self.player, 1)
        self.assertEqual((late.quest.stage, late.xp), ("done", CYCLOPS_XP))  # helped, but his own is still to come
        self.run_time(BODY_TIME + QUIET_TIME + 0.5)
        self.assertNotEqual(self.cyclops.id, first_id)
        self.assertEqual(self.cyclops.came_for, {late.id})

    def test_one_who_only_hit_him_and_ran_away_does_not_keep_him(self):
        self.run_time(QUIET_TIME + 7)
        self.wound(self.player, 100)  # he has not reached his place yet
        late = self.add("Ona", "done")
        self.run_time(2 * WALK_TIME + QUIET_TIME + 5)
        self.assertTrue(self.world.is_hunted(late))

    def test_two_who_finish_together_see_the_same_one(self):
        self.run_time(QUIET_TIME + 1)
        late = self.add("Ona", "done")
        self.world.take_events()
        self.run_time(0.1)
        self.assertLessEqual(self.cyclops.position[1], FAR_IN_THE_SEA)
        both = {self.player.id, late.id}
        self.assertIn(HuntEvent(id=self.cyclops.id, came_for=both), self.world.take_events())
        self.assertEqual(self.cyclops.info().came_for, both)

    def test_after_the_victory_aithra_tells_the_truth(self):
        self.player.quest = Quest("won")
        self.player.position = (AITHRA_TILE[0], AITHRA_TILE[1] + 1)
        self.assertTrue(self.world.talk(self.player))
        self.assertEqual(self.player.quest.stage, "told")
        self.assertTrue(self.player.quest.has_pitchfork)

    def call(self, player):
        player.position = (SHELL_TILE[0], SHELL_TILE[1] + 1)
        self.now += 5
        return self.invasion.call(player, self.now)

    def test_after_the_story_he_comes_only_when_the_shell_calls(self):
        self.player.quest = Quest("told")
        self.run_time(120)
        self.assertIsNone(self.cyclops)
        self.world.take_events()
        self.assertTrue(self.call(self.player))
        self.assertIn(BlowEvent(id=self.player.id), self.world.take_events())
        self.run_time(CALLED_TIME - 0.5)
        self.assertIsNone(self.cyclops)
        self.run_time(1)
        self.assertLessEqual(self.cyclops.position[1], FAR_IN_THE_SEA)
        self.assertTrue(self.world.is_hunted(self.player))
        self.assertFalse(self.call(self.player))  # one is enough
        self.player.position = (30, 30)
        self.run_time(WALK_TIME)
        self.cyclops.lost_to[self.player.id] = 40
        self.wound(self.player, 1)
        self.assertEqual((self.player.quest.stage, self.player.xp), ("told", CYCLOPS_XP))
        self.assertFalse(self.call(self.player))  # the beaten one still lies there
        self.run_time(BODY_TIME + 60)
        self.assertIsNone(self.cyclops)
        self.assertTrue(self.call(self.player))

    def test_who_may_blow_into_the_shell(self):
        for stage in ("new", "fetching", "raked", "done", "won"):
            self.player.quest = Quest(stage)
            self.assertFalse(self.call(self.player), stage)
        self.player.quest = Quest("told")
        self.player.position = (SHELL_TILE[0], SHELL_TILE[1] + 3)
        self.assertFalse(self.invasion.call(self.player, self.now))

    def test_nobody_comes_when_the_caller_has_left(self):
        self.player.quest = Quest("told")
        self.call(self.player)
        self.world.remove(self.player.id)
        self.run_time(CALLED_TIME * 3)
        self.assertIsNone(self.cyclops)

    def test_a_newcomer_and_a_caller_get_the_same_one(self):
        other = self.add("Ona", "told")
        self.assertTrue(self.call(other))
        self.run_time(QUIET_TIME + 0.5)
        self.assertEqual(self.cyclops.came_for, {self.player.id, other.id})

    def roars(self):
        return sum(isinstance(e, RoarEvent) for e in self.world.take_events())

    def test_he_roars_once_when_he_lands_and_once_when_he_gets_angry(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        self.assertEqual(self.roars(), 1)
        self.wound(self.player, self.cyclops.stats.max_hp // 2)
        self.assertTrue(self.cyclops.is_enraged)
        self.run_time(ROAR_TIME * 2)
        self.assertEqual(self.roars(), 1)
        self.assertAlmostEqual(self.cyclops.attack_pause, self.cyclops.stats.attack_pause * RAGE_PAUSE)

    def test_he_stands_still_while_he_roars(self):
        while not self.roars():
            self.run_time(0.05)
        place = self.cyclops.position
        self.run_time(ROAR_TIME - 0.2)
        self.assertEqual(self.cyclops.position, place)

    def test_he_is_stronger_when_several_players_wait_for_him(self):
        self.add("Ona", "done")
        self.add("Petras", "raked")
        self.run_time(QUIET_TIME + 1)
        hp = stats_of("cyclops", None).max_hp + HP_FOR_EACH_HELPER
        self.assertEqual((self.cyclops.hp, self.cyclops.stats.max_hp, self.cyclops.info().max_hp), (hp, hp, hp))

    def slam_with(self, *players):
        """He strikes the ground. Each player is (unit, how far from him he stands when it lands)."""
        self.run_time(QUIET_TIME + WALK_TIME)
        self.now += 5
        self.cyclops.strike = None
        x, y = self.cyclops.position
        self.world.slam(self.cyclops, self.now)
        for player, away in players:
            player.position = (x + away, y)
        self.world.tick(self.now + SLAM_DELAY - 0.05)
        self.assertTrue(all(player.hp == player.stats.max_hp for player, _ in players))
        self.world.tick(self.now + SLAM_DELAY)

    def test_a_blow_to_the_ground_hurts_everyone_near(self):
        ona, away, raking = self.add("Ona", "done"), self.add("Petras", "done"), self.add("Rasa", "fetching")
        self.slam_with((self.player, 1), (ona, -2), (away, SLAM_REACH + 0.5), (raking, 1))
        for player in (self.player, ona):
            self.assertIn(player.stats.max_hp - player.hp, range(SLAM_DAMAGE[0], SLAM_DAMAGE[1] + 1))
        self.assertEqual(away.hp, away.stats.max_hp)  # ran away in time
        self.assertEqual(raking.hp, raking.stats.max_hp)  # it is not her fight yet

    def test_he_uses_both_blows_in_a_fight(self):
        self.run_time(QUIET_TIME + WALK_TIME)
        self.world.take_events()
        for _ in range(40):
            x, y = self.cyclops.position
            self.player.position = (x + 1, y)
            self.world.set_hp(self.player, self.player.stats.max_hp)
            self.run_time(0.5)
        slams = sum(isinstance(e, SlamEvent) for e in self.world.take_events())
        self.assertIn(slams, range(2, 5))


class SavedVictoryTest(unittest.TestCase):
    def test_victory_is_saved_and_told_to_the_winner(self):
        game = Game(Storage())
        account = "the account of Jonas"
        character = game.storage.create(account, Profile("Jonas"))
        unit = game.island.add_player(character.profile, character.id, Quest("done"))
        connection = Mock(spec=Connection, account=account, unit=unit, world=game.island)
        game.connections["socket"] = connection
        now = 100.0
        game.advance(now)
        game.advance(now + QUIET_TIME)
        cyclops = game.invasion.enemy.unit
        cyclops.lost_to[unit.id] = cyclops.stats.max_hp
        cyclops.respawn_at = inf  # as after a real blow
        game.island.set_hp(cyclops, 0)
        game.advance(now + QUIET_TIME + 0.05)
        connection.send.assert_called_once_with(ProgressEvent(quest=Quest("won"), xp=CYCLOPS_XP))
        self.assertEqual(game.storage.characters_of(account)[0].quest.stage, "won")


if __name__ == "__main__":
    unittest.main()

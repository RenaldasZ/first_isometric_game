import json
import random
import unittest
from dataclasses import asdict, replace

from client.core.minotaur_unit import MinotaurUnit
from client.core.state import GameState
from client.story.tasks import task_text
from server.minotaur import Minotaur, end_of_run
from server.world import World
from shared.crete import ARIADNE_ASIDE_TILE, CRETE_BLOCKED, CROWD, CROWD_TILES, THESEUS_CROWD_TILE, THESEUS_SHIP_TILE
from shared.labyrinth import CAMP, LABYRINTH_BLOCKED, STRAW, THESEUS_TILE
from shared.minotaur import HALL_GROUND, STONES_FALL_IN, opens_toward
from shared.places import PLACES
from shared.profile import Profile
from shared.quests import Quest, home_of, is_gone, place_of
from shared.units import distance

MET = Quest("returned", place="labyrinth", leap="learned", has_thread=True, has_met_daedalus=True, has_met_theseus=True)
FRAME = 0.05  # seconds
ASTERIUS_TASKS = ("none", "calmed", "led", "cheered", "told", "asked", "parted", "sailed")


class Fight:
    """A player in the dark hall, without a server and without a picture."""

    def __init__(self, leaps: bool, quest: Quest = MET) -> None:
        random.seed(4)
        self.world = World(PLACES["labyrinth"])
        self.minotaur = Minotaur(self.world)
        self.player = self.world.add_player(Profile("Ona"), "ona", quest, 5000)
        self.player.position = 24, 18
        self.leaps = leaps
        self.now = 0.0
        self.events = []

    def play(self, seconds: float, until=lambda: False) -> None:
        end = self.now + seconds
        while self.now < end and not until():
            self.now += FRAME
            self.world.tick(self.now)
            self.minotaur.think(self.now)
            beast = self.minotaur.beast
            if self.leaps and beast and beast.runs and beast.runs.is_at(self.player.position):
                if beast.runs.meets_in(self.player.position, self.now - beast.starts_at) <= 0.55:
                    self.minotaur.leap(self.player, self.now)
            self.events += self.world.take_events()

    def play_until(self, stage: str, seconds: float = 120) -> None:
        self.play(seconds, until=lambda: self.minotaur.stage == stage)

    def win(self) -> None:
        self.play_until("rage")
        while self.minotaur.stage == "rage" and self.now < 400:
            self.minotaur.call_by_name(self.player, self.now)
            self.play(1.0)
        self.play_until("lies")
        x, y = self.minotaur.beast.unit.position
        self.player.position = min((t for t in HALL_GROUND if t != (x, y)), key=lambda t: distance(t, (x, y)))


class MinotaurTest(unittest.TestCase):
    def test_he_comes_only_for_those_whom_theseus_has_told(self) -> None:
        fight = Fight(leaps=True, quest=replace(MET, has_met_theseus=False))
        fight.play(5)
        self.assertIsNone(fight.minotaur.beast)
        fight = Fight(leaps=True)
        fight.play(1)
        self.assertEqual(fight.minotaur.stage, "comes")

    def test_whoever_leaps_and_calls_his_name_wins(self) -> None:
        fight = Fight(leaps=True)
        fight.win()
        self.assertEqual(fight.minotaur.stage, "lies")
        self.assertEqual(len(fight.minotaur.broken), 4)
        winners = fight.minotaur.call_by_name(fight.player, fight.now)
        self.assertEqual([unit.id for unit in winners], ["ona"])
        self.assertTrue(fight.player.quest.leads_out)
        self.assertGreater(fight.player.xp, 5000)
        fight.play_until("still", 30)
        self.assertEqual(fight.minotaur.stage, "still")

    def test_whoever_only_stands_does_not_win(self) -> None:
        fight = Fight(leaps=False)
        fight.play(110, until=lambda: not fight.player.is_alive)
        self.assertFalse(fight.player.is_alive)
        self.assertEqual(fight.minotaur.stage, "horns")

    def test_blows_do_not_hurt_him_and_his_name_only_helps_in_rage(self) -> None:
        fight = Fight(leaps=True)
        fight.play_until("horns")
        fight.play(3)
        beast = fight.minotaur.beast.unit
        self.assertEqual(beast.hp, beast.stats.max_hp)
        self.assertEqual(fight.minotaur.call_by_name(fight.player, fight.now), [])
        self.assertFalse(any(event.type == "act" for event in fight.events))

    def test_stones_fall_where_the_players_stood(self) -> None:
        fight = Fight(leaps=True)
        fight.play_until("rage")
        fight.minotaur._loosen_stones(fight.now)
        places = fight.world.take_events()[-1].places
        self.assertIn(fight.player.position, [tuple(place) for place in places])
        hp = fight.player.hp
        fight.minotaur._drop_stones(fight.now + STONES_FALL_IN)
        self.assertLess(fight.player.hp, hp)

    def test_he_leaves_an_empty_hall_and_comes_again(self) -> None:
        fight = Fight(leaps=True)
        fight.play_until("horns")
        fight.player.position = CAMP
        fight.play(60, until=lambda: fight.minotaur.stage == "away")
        self.assertEqual(fight.minotaur.stage, "away")
        self.assertFalse(any(unit.kind == "minotaur" for unit in fight.world.units.values()))
        fight.player.position = 24, 18
        fight.play(1)
        self.assertEqual(fight.minotaur.stage, "comes")

    def test_whoever_comes_too_late_meets_him_again(self) -> None:
        fight = Fight(leaps=True)
        fight.win()
        fight.minotaur.call_by_name(fight.player, fight.now)
        fight.play_until("still", 30)
        late = fight.world.add_player(Profile("Jonas"), "jonas", MET, 5000)
        late.position = 25, 19
        fight.play(20)
        self.assertEqual(fight.minotaur.stage, "still")  # the winner is still here
        fight.player.position = CAMP
        fight.play(20, until=lambda: fight.minotaur.stage == "comes")
        self.assertEqual(fight.minotaur.stage, "comes")

    def test_everybody_in_the_hall_wins_together(self) -> None:
        fight = Fight(leaps=True)
        fight.win()
        friend = fight.world.add_player(Profile("Jonas"), "jonas", MET, 5000)
        friend.position = 25, 19
        self.assertEqual(len(fight.minotaur.call_by_name(fight.player, fight.now)), 2)
        self.assertTrue(friend.quest.leads_out)

    def test_the_thrown_players_and_he_stay_in_the_hall(self) -> None:
        fight = Fight(leaps=False)
        for _ in range(60):
            fight.play(1)
            if fight.player.is_alive:
                self.assertIn(fight.player.position, HALL_GROUND)

    def test_there_is_a_place_to_run_from_at_everybody(self) -> None:
        for tile in HALL_GROUND:
            self.assertTrue(any(distance(start, tile) >= 6 and end_of_run(start, tile) for start in HALL_GROUND), tile)
            self.assertAlmostEqual(distance((0, 0), opens_toward(tile)), 1, places=1)

    def test_the_client_understands_every_stage(self) -> None:
        fight = Fight(leaps=True)
        state = GameState()
        state.apply_message({"type": "minotaur", "stage": "dark", "seconds": 2.0, "broken_pillars": [1]})
        self.assertEqual((state.minotaur_stage, state.hall_broken_pillars), ("dark", {1}))
        self.assertGreaterEqual(state.minotaur_stage_lasts, 2.0)
        fight.play(1)
        unit = fight.minotaur.beast.unit
        self.assertIsInstance(GameState._make_unit(json.loads(fight.world.units[unit.id].info().model_dump_json())), MinotaurUnit)


class WayHomeTest(unittest.TestCase):
    def test_from_the_hall_to_the_island(self) -> None:
        labyrinth = World(PLACES["labyrinth"])
        player = labyrinth.add_player(Profile("Ona"), quest=replace(MET, asterius="calmed"))
        self.assertEqual(player.position, CAMP)
        player.position = 5, 19
        self.assertFalse(labyrinth.lead_out(player))  # far from Theseus
        player.position = CAMP
        self.assertLessEqual(distance(min(((30, 33), (31, 33)), key=lambda t: distance(t, THESEUS_TILE)), THESEUS_TILE), 2.3)
        player.position = 31, 33
        self.assertTrue(labyrinth.lead_out(player))
        self.assertEqual((player.quest.asterius, player.quest.place), ("led", "crete"))

        crete = World(PLACES["crete"])
        player = crete.add_player(Profile("Ona"), quest=player.quest)
        for tile, after in ((ARIADNE_ASIDE_TILE, "led"), (THESEUS_CROWD_TILE, "cheered"), (ARIADNE_ASIDE_TILE, "told")):
            player.position = tile[0] - 1, tile[1]
            crete.talk(player)
            self.assertEqual(player.quest.asterius, after)

        throne = World(PLACES["throne"])
        player = throne.add_player(Profile("Ona"), quest=replace(player.quest, place="throne"))
        x, y = place_of("minos", player.quest)
        player.position = x, y + 1
        throne.talk(player)
        self.assertEqual(player.quest.asterius, "asked")

        player = crete.add_player(Profile("Ona"), quest=replace(player.quest, place="crete"))
        player.position = 21, 31
        self.assertFalse(crete.go_home(player))  # Theseus waits by his ship
        player.position = THESEUS_SHIP_TILE[0] + 1, THESEUS_SHIP_TILE[1]
        self.assertTrue(crete.talk(player))
        player.position = 21, 31
        self.assertTrue(crete.go_home(player))
        self.assertEqual((player.quest.asterius, player.quest.place), ("sailed", "island"))

    def test_who_is_where(self) -> None:
        self.assertEqual(home_of("theseus", MET), "labyrinth")
        for task in ASTERIUS_TASKS[2:]:
            quest = replace(MET, asterius=task)
            self.assertEqual({home_of("theseus", quest), home_of("ariadne", quest)}, {"crete"})
            self.assertEqual(is_gone("icarus", quest), task in ("asked", "parted", "sailed"))

    def test_the_crowd_leaves_the_road_free(self) -> None:
        self.assertEqual(len(CROWD), 14)
        self.assertFalse(CROWD_TILES & CRETE_BLOCKED)
        self.assertFalse({(x, y) for x in (21, 22) for y in range(13, 20)} & CROWD_TILES)

    def test_the_straw_does_not_close_the_room(self) -> None:
        self.assertNotIn(CAMP, STRAW)
        self.assertFalse(STRAW & LABYRINTH_BLOCKED)

    def test_there_is_always_a_task(self) -> None:
        for task in ASTERIUS_TASKS:
            for place in ("labyrinth", "yard", "throne", "crete", "seabed", "island", "forest"):
                text = task_text(replace(MET, asterius=task, place=place), 6, False, False)
                self.assertTrue(text, (task, place))
                self.assertNotIn("Asterij", text)  # the name must be a secret of the player

    def test_an_older_character_has_not_met_him(self) -> None:
        saved = asdict(MET)
        del saved["asterius"]
        self.assertEqual(GameState._read_quest(json.loads(json.dumps(saved))), MET)


if __name__ == "__main__":
    unittest.main()

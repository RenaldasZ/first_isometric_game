import time
from collections import deque
from dataclasses import dataclass, field

from client.core.beast_unit import BeastUnit
from client.core.bull_unit import BullUnit
from client.core.minotaur_unit import MinotaurUnit
from client.core.sheep_unit import SheepUnit
from client.core.unit import Unit
from shared.bees import GATHERING_TIME, Swarm
from shared.forest import FEATHERS, SHORE_TILE
from shared.homecoming import Stage, closed_tiles, is_way_out_free, room_of_giant
from shared.crete import ARIADNE_ASIDE_TILE, CROWD_TILES, THESEUS_SHIP_TILE
from shared.minotaur import HALL, is_fighting
from shared.minotaur import Stage as MinotaurStage
from shared.places import PLACES, Place
from shared.profile import Profile
from shared.quests import Quest, wax_time
from shared.units import PEACEFUL, distance
from shared.world import HAY_TILES, VEGETABLES, Direction, Tile, neighbor

SEES_FOE_FROM = 8  # tiles
LONG_AGO = 1000.0  # seconds
SEES_LEADER_FROM = 12
BOARS = ("boar", "boar_leader")
BEASTS = (*BOARS, "wolf", "lycaon")
MESSAGES_KEPT = 50


@dataclass(frozen=True, eq=False)  # two equal messages are still two messages
class ChatMessage:
    name: str
    text: str
    is_mine: bool
    time: float = field(default_factory=time.monotonic)


@dataclass(frozen=True, eq=False)
class FlyingRock:
    """What the server tells about a rock while it is still in the hand of Polyphemus."""

    end: tuple[float, float]  # on the map
    hits_pillar: bool
    flies_for: float  # seconds


class GameState:
    """The client's copy of the world, kept in sync by server messages."""

    def __init__(self) -> None:
        self.client_id: str | None = None
        self.units: dict[str, Unit] = {}
        self.quest = Quest()  # the local player's task
        self.xp = 0  # the local player's experience
        self.swarms: dict[str, Swarm] = {}  # by the id of the player whom the bees chase
        self.chat: deque[ChatMessage] = deque(maxlen=MESSAGES_KEPT)  # the oldest one is the first
        self.cave_stage: Stage = "day"  # what happens in the cave, if the player is there
        self.cave_stage_began_at = 0.0
        self.broken_pillars: set[int] = set()  # in the cave
        self.smoke_began_at: float | None = None  # when Polyphemus struck the fire and could not see any more
        self.rock: FlyingRock | None = None  # the one that Polyphemus throws now, when he has already aimed
        self.minotaur_stage: MinotaurStage = "away"  # what happens in the dark hall, if the player is in the labyrinth
        self.minotaur_stage_began_at = 0.0
        self.hall_broken_pillars: set[int] = set()
        self.stone_places: list[tuple[float, float]] = []  # where the last stones fall from the roof
        self.stones_fall_in = 0.0  # seconds
        self.stones_loosened = 0  # how many times
        self.has_seen_depth = False  # the farthest room of the labyrinth, since the player came in
        self._unanswered_moves = 0

    @property
    def smoke_lasts(self) -> float | None:
        """Seconds since Polyphemus struck the fire."""
        return None if self.smoke_began_at is None else time.monotonic() - self.smoke_began_at

    @property
    def place(self) -> Place:
        """Where the local player is."""
        return PLACES[self.quest.place]

    @property
    def blocked(self) -> frozenset[Tile]:
        """Where the local player cannot walk now."""
        sheep = [unit.body for unit in self.units.values() if isinstance(unit, SheepUnit)]
        giants = [room_of_giant(unit.tile) for unit in self.units.values() if unit.kind == "polyphemus"]
        icarus = {SHORE_TILE} if self.place.name == "forest" and self.quest.is_icarus_on_shore else set()
        bull = self.bull.body if self.bull and self.player and self.player.tile not in self.bull.body else ()
        return self.place.blocked.union(closed_tiles(self.cave_stage), icarus, bull, self._crowd, *sheep, *giants)

    @property
    def _crowd(self) -> frozenset[Tile]:
        """After the labyrinth, on Crete. Other players do not see them, so the server knows nothing about it."""
        quest = self.quest
        if self.place.name != "crete" or not quest.is_free or quest.asterius == "sailed":
            return frozenset()
        return frozenset({ARIADNE_ASIDE_TILE, THESEUS_SHIP_TILE}) if quest.is_leaving_crete else CROWD_TILES | {ARIADNE_ASIDE_TILE}

    @property
    def is_door_shut(self) -> bool:
        return not is_way_out_free(self.cave_stage)

    @property
    def cave_stage_lasts(self) -> float:
        """Seconds."""
        return time.monotonic() - self.cave_stage_began_at

    @property
    def minotaur_stage_lasts(self) -> float:
        return time.monotonic() - self.minotaur_stage_began_at

    @property
    def bull(self) -> BullUnit | None:
        """Over whom the players leap: in the labyrinth it is the Minotaur."""
        return next((unit for unit in self.units.values() if isinstance(unit, BullUnit)), None)

    @property
    def polyphemus(self) -> Unit | None:
        return next((unit for unit in self.units.values() if unit.kind == "polyphemus"), None)

    @property
    def player(self) -> Unit | None:
        """The local player, or None until the server has sent the initial state."""
        return self.units.get(self.client_id) if self.client_id else None

    @property
    def player_count(self) -> int:
        return sum(unit.kind == "player" for unit in self.units.values())

    @property
    def living_enemies(self) -> dict[str, Unit]:
        return {
            i: u for i, u in self.units.items()
            if u.kind != "player" and u.kind not in PEACEFUL and u.is_alive
            and (u.kind != "polyphemus" or self.cave_stage == "fight")
        }

    @property
    def is_chased_by_bees(self) -> bool:
        return self.client_id in self.swarms

    @property
    def boss(self) -> Unit | None:
        """The living cyclops from the sea, if there is one."""
        return next((unit for unit in self.living_enemies.values() if unit.kind == "cyclops"), None)

    @property
    def living_boars(self) -> list[Unit]:
        return [unit for unit in self.living_enemies.values() if unit.kind in BOARS]

    @property
    def boar_leader(self) -> Unit | None:
        return next((unit for unit in self.living_boars if unit.kind == "boar_leader"), None)

    @property
    def living_wolves(self) -> list[Unit]:
        return [unit for unit in self.living_enemies.values() if unit.kind == "wolf"]

    @property
    def lycaon(self) -> Unit | None:
        """Only while he is not beaten."""
        return next((unit for unit in self.living_enemies.values() if unit.kind == "lycaon"), None)

    @property
    def is_hunted(self) -> bool:
        """The living cyclops came for the local player, and not only for others."""
        return self.boss is not None and self.client_id in self.boss.came_for

    @property
    def is_sea_calm(self) -> bool:
        """No cyclops is here, not even a beaten one."""
        return all(unit.kind != "cyclops" for unit in self.units.values())

    @property
    def foe(self) -> Unit | None:
        """The same cyclops, unless he is far away and came for somebody else."""
        boss, player = self.boss, self.player
        if boss and player and (
            self.is_hunted or distance(boss.position, player.position) < SEES_FOE_FROM
        ):
            return boss
        return None

    @property
    def strong_foe(self) -> Unit | None:
        """The one whose HP is worth a long bar: a cyclops, or the wounded leader of the boars or of the wolves."""
        if self.cave_stage == "fight" and self.polyphemus:
            return self.polyphemus
        if is_fighting(self.minotaur_stage) and self.bull and self.player and self.player.tile in HALL:
            return self.bull
        leader, player = self.boar_leader or self.lycaon, self.player
        if self.foe or not leader or not player:
            return self.foe
        is_near = distance(leader.position, player.position) < SEES_LEADER_FROM
        return leader if is_near and leader.hp < leader.stats.max_hp else None

    def predict_move(self, direction: Direction) -> None:
        """Move the local player right away instead of waiting for the server's reply."""
        target = neighbor(self.player.tile, direction, self.blocked)
        if target:
            self.player.move_to(target)
        self._unanswered_moves += 1

    def apply_message(self, message: dict) -> None:
        unit = self.units.get(message.get("id"))
        match message["type"]:
            case "init":
                self.client_id = message["client_id"]
                self.units = {
                    unit_id: self._make_unit(info) for unit_id, info in message["units"].items()
                }
                self.quest = self._read_quest(message["quest"])
                self.xp = message["xp"]
                self._unanswered_moves = 0
                self.swarms = {}
                self._change_cave(message.get("cave") or {"stage": "day", "seconds": 0})
                self._change_hall(message.get("minotaur") or {"stage": "away", "seconds": 0, "broken_pillars": []})
            case "minotaur":
                self._change_hall(message)
            case "stones":
                self.stone_places, self.stones_fall_in = [tuple(place) for place in message["places"]], message["falls_in"]
                self.stones_loosened += 1
            case "act" if isinstance(unit, MinotaurUnit):
                unit.act(message["name"], tuple(message["position"]), message["toward"] and tuple(message["toward"]))
            case "named" if unit:
                unit.say(message["words"])
            case "cave":
                self._change_cave(message)
            case "progress":
                self.quest = self._read_quest(message["quest"])
                self.xp = message["xp"]
            case "level" if unit:
                unit.reach_level(message["level"], message["hp"])
            case "spawn":
                self.units[message["id"]] = self._make_unit(message)
            case "leave":
                self.units.pop(message["id"], None)
                self.swarms.pop(message["id"], None)
            case "move" if isinstance(unit, BeastUnit):
                unit.walk_to(tuple(message["position"]), message["gait"])
            case "move" if isinstance(unit, SheepUnit):
                unit.walk_to(tuple(message["position"]), message["direction"], message["gait"])
            case "scrape" if unit and message["target_id"] in self.units:
                unit.scrape(self.units[message["target_id"]])
            case "charge" if unit:
                unit.charge(tuple(message["end"]))
            case "gore" if unit and message["target_id"] in self.units:
                unit.gore(self.units[message["target_id"]], tuple(message["position"]))
            case "daze" if unit:
                unit.daze(tuple(message["position"]))
            case "hurry" if unit:
                unit.hurries_made += 1
            case "leap" if unit:
                unit.leap(tuple(message["way"]), tuple(message["over"]), tuple(message["end"]), message["meets_in"])
            case "toss" if unit:
                unit.toss(tuple(message["way"]), tuple(message["position"]))
            case "call" if unit:
                unit.call()
            case "strength" if unit:
                unit.change_strength(message["hp"], message["max_hp"])
            case "move" if unit:
                self._apply_move(unit, tuple(message["position"]))
            case "attack" if unit and unit is not self.player:  # ours was shown when we pressed
                target = self.units.get(message["target_id"])
                if target:
                    unit.attack(target)
            case "skill" if unit and unit is not self.player:
                unit.use_skill(message["slot"], tuple(message["way"]))
                if unit.kind == "polyphemus":
                    self.rock = None  # where the new one will fall is not known yet
            case "push" if unit:
                unit.push_to(tuple(message["position"]))
            case "rock" if unit:
                self.rock = FlyingRock(tuple(message["end"]), message["hits_pillar"], message["flies_for"])
            case "pillar":
                self.broken_pillars.add(message["pillar"])
            case "smoke":
                self.smoke_began_at = time.monotonic()
            case "slam" if unit:
                unit.slams_made += 1
            case "hunt" if unit:
                unit.came_for = set(message["came_for"])
            case "roar" if unit:
                unit.roars_made += 1
            case "said":
                self.chat.append(ChatMessage(message["name"], message["text"], message["id"] == self.client_id))
                if unit:  # otherwise that player is in another place
                    unit.say(message["text"])
            case "armed" if unit:
                unit.take_pitchfork()
            case "rake" if unit and unit is not self.player:
                unit.rake(HAY_TILES[message["pile"]])
            case "blow" if unit and unit is not self.player:
                unit.blow()
            case "heave" if unit and unit is not self.player:
                unit.heave()
            case "lift" if unit and unit is not self.player:
                unit.lift()
            case "pick" if unit and unit is not self.player:
                unit.pick(VEGETABLES[message["vegetable"]][0])
            case "gather" if unit and unit is not self.player:
                unit.gather()
            case "wax" if unit:
                self.swarms[message["id"]] = Swarm(wax_time(unit.weapon) + GATHERING_TIME)
                if unit is not self.player:
                    unit.take_wax()
            case "sting" if unit:
                unit.stings_made += 1
            case "calm":
                self.swarms.pop(message["id"], None)
            case "hp" if unit:
                unit.hp = message["hp"]

    def _change_cave(self, message: dict) -> None:
        self.cave_stage = message["stage"]
        self.broken_pillars = set(message.get("broken_pillars", ()))
        if not message.get("is_smoky"):
            self.smoke_began_at = None
        elif self.smoke_began_at is None:  # it was there before the player
            self.smoke_began_at = time.monotonic() - LONG_AGO
        self.cave_stage_began_at = time.monotonic() - message["seconds"]

    def _change_hall(self, message: dict) -> None:
        self.minotaur_stage = message["stage"]
        self.minotaur_stage_began_at = time.monotonic() - message["seconds"]
        self.hall_broken_pillars = set(message["broken_pillars"])

    def _apply_move(self, unit: Unit, tile: Tile) -> None:
        if unit is not self.player:
            unit.move_to(tile)
            return
        # After a new connection, replies to moves from before it may still arrive.
        self._unanswered_moves = max(0, self._unanswered_moves - 1)
        # Older replies describe where we were; only the latest one can prove us wrong.
        if self._unanswered_moves <= 0 and tile != unit.tile:
            unit.correct(tile)

    @staticmethod
    def _read_quest(info: dict) -> Quest:
        return Quest(
            info["stage"], tuple(info["strokes"]), tuple(info["picked"]), info["has_food"],
            info.get("place", "island"), info.get("has_met_heracles", False),
            info.get("lesson", "none"), tuple(info.get("drills", (0, 0))),
            info.get("wolf_hunt", "none"), info.get("wolves_beaten", 0),
            info.get("lycaon", "none"), info.get("icarus", "none"),
            tuple(info.get("feathers", (False,) * len(FEATHERS))), info.get("has_wax", False),
            info.get("has_seen_cave", False), info.get("knows_father", False), info.get("crete", "none"), info.get("has_met_minos", False),
            info.get("ring", "none"), info.get("leap", "none"), info.get("leaps", 0), info.get("has_thread", False),
            info.get("has_met_daedalus", False), info.get("has_met_theseus", False), info.get("asterius", "none"),
        )

    @staticmethod
    def _make_unit(info: dict) -> Unit:
        profile = Profile(**info["profile"]) if info.get("profile") else None
        unit_class = BeastUnit if info["kind"] in BEASTS else {"sheep": SheepUnit, "bull": BullUnit, "minotaur": MinotaurUnit}.get(info["kind"], Unit)
        unit = unit_class(
            tuple(info["position"]), info["direction"], info["kind"], info["hp"], profile,
            info["weapon"] if info["kind"] == "player" else "pitchfork", info.get("max_hp"), info.get("level", 1),
        )
        unit.came_for = set(info.get("came_for", ()))
        return unit

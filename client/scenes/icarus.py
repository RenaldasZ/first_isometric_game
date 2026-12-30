from collections.abc import Callable

from ursina import Vec3, time

from client.core.unit import Unit
from client.scenes.flight import LIES_HIGH, LIES_TOWARD, Flight
from client.scenes.speaker import Speaker
from client.story.conversations import (
    ICARUS, ICARUS_BY_BOAT, ICARUS_FLIES, ICARUS_GETS_FEATHERS, ICARUS_GETS_WAX, ICARUS_HAS_SEEN, ICARUS_IN_BUSH, ICARUS_MEETS, ICARUS_ON_CRETE, ICARUS_READY, ICARUS_SAILS, ICARUS_WAITS,
    ICARUS_WAITS_FOR_WAX, ICARUS_WAITS_FOR_WINGS, ICARUS_WAITS_ON_CRETE, Conversation,
)
from client.world.bodies import loop
from client.world.cleanup import set_enabled
from client.world.effects import STEP_DUST, Flying
from client.world.feathers import FallingLeaves, PathFeathers
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.crete import CRETE_ICARUS_TILE
from shared.forest import BUSH_TILE, ICARUS_TILE, SHORE_TILE
from shared.quests import Quest, is_gone
from shared.units import distance
from shared.world import Tile

LOOKS_AT_PATH = (-0.35, 1)
LOOKS_ON_SHORE = (0.25, 1)
LOOKS_AT_PALACE = (-0.2, -1)
FALLS_WHEN_NEARER = 6.5  # tiles
BRANCHES_HOLD, FALLING_TIME = 0.55, 0.80  # seconds: from the first crack, and in the air. See make_crack in tools/make_sounds.py
FALLS_FROM = 3.4  # tiles


class Icarus(Speaker):
    """The young man with wings. He falls out of a tree in front of the player, and then sits under it.

    When his wings are ready he flies, and after that he lies in a bush. At the end he waits by the boat."""

    turns_to_player = False  # he does not stand up until he goes to the boat

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("icarus", ICARUS, LOOKS_AT_PATH, on_talked)
        loop(self.character.body, "sit")
        self.character.acting = {"sit": 1.0}
        self.feathers = PathFeathers()
        self.cracked_for: float | None = None  # seconds since the first branch cracked; None = he is still in the tree
        self.has_landed = False  # after he fell out of the tree
        self.sits_in_boat = False
        self.quest = Quest()  # of the player, as it was in the last frame
        self.flight = Flight(self.character, LOOKS_AT_PATH)

    def name_for(self, quest: Quest) -> str:
        return "Ikaru" if quest.has_met_icarus else "nepažįstamuoju"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if not quest.has_met_icarus:
            return ICARUS_MEETS
        if quest.gathers_feathers:
            return ICARUS_WAITS
        if quest.has_all_feathers:
            return ICARUS_GETS_FEATHERS
        if quest.seeks_wax:
            return ICARUS_WAITS_FOR_WAX
        if quest.brings_wax:
            return ICARUS_GETS_WAX
        if quest.awaits_wings:
            return self.chat(ICARUS_WAITS_FOR_WINGS)
        if quest.icarus == "ready":
            return ICARUS_FLIES
        if quest.is_icarus_on_shore:
            return ICARUS_SAILS if quest.seeks_companion else self.chat(ICARUS_BY_BOAT)
        return ICARUS_HAS_SEEN if quest.icarus == "flown" else self.chat(ICARUS_IN_BUSH)

    def is_near(self, player: Unit) -> bool:
        return self.has_landed and not self.flight.is_on and super().is_near(player)

    def forget(self) -> None:
        """Another player comes, and for them he is still in the tree."""
        self.stop_talking()
        self.times_chatted = 0
        self.cracked_for, self.has_landed = None, False
        self.quest = Quest()
        self.flight.stop()
        self.turns_to_player = False
        self._move_to(ICARUS_TILE, LOOKS_AT_PATH)

    def _move_to(self, tile: Tile, looks_toward: tuple[float, float]) -> None:
        self.unit.position = self.unit.tile = tile
        self.unit.looks_toward = self.looks_toward = looks_toward

    def sit_in_boat(self, sits: bool) -> None:
        if sits != self.sits_in_boat:
            self.sits_in_boat = sits
            self.flight.stop() if sits else self.flight.stand()

    def _notice_news(self, player: Unit | None, quest: Quest) -> None:
        """He flies only when the player has just talked to him. Whoever comes later finds him in the bush."""
        if quest.is_icarus_in_bush and not self.quest.is_icarus_in_bush:
            if player and self.quest.icarus == "ready":
                self.flight.begin(player.position)
            else:
                self.flight.lie_down()
            self._move_to(BUSH_TILE, LIES_TOWARD)
        if quest.is_icarus_on_shore and not self.quest.is_icarus_on_shore:
            self.flight.stand()
            self.turns_to_player = True
            self._move_to(SHORE_TILE, LOOKS_ON_SHORE)
        self.quest = quest
        is_mended = quest.icarus == "ready" or quest.is_icarus_in_bush or quest.is_icarus_on_shore
        for part, is_seen in (("broken_rod", not is_mended), ("new_feathers", is_mended)):
            node = self.character.body.find(f"**/{part}")
            node.show() if is_seen else node.hide()

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        self._notice_news(player, quest)
        if quest.has_met_icarus:
            self.has_landed = True
        elif self.cracked_for is not None:
            self.cracked_for += time.dt
        elif quest.seeks_icarus and player and distance(player.position, ICARUS_TILE) < FALLS_WHEN_NEARER:
            self.cracked_for = 0.0
            sounds.play("crack", to_3d(*ICARUS_TILE))
            FallingLeaves(ICARUS_TILE)
        falls_for = (self.cracked_for or 0) - BRANCHES_HOLD
        if falls_for >= FALLING_TIME and not self.has_landed:
            self.has_landed = True
            Flying(STEP_DUST, to_3d(*ICARUS_TILE, height=0.1))
        set_enabled(self.feathers, quest.knows_third_path)
        set_enabled(self.character, quest.knows_third_path and not quest.has_departed and (self.has_landed or falls_for > 0))
        self.character.has_no_signs = not quest.has_met_icarus or self.flight.is_on or self.sits_in_boat  # or nobody knows his name yet
        super().refresh(player, quest, is_hunted)
        if quest.is_icarus_in_bush:
            self.character.position += Vec3(0, LIES_HIGH, 0)
            set_enabled(self.character.ring, False)  # it would lie on the leaves
        self.flight.refresh()
        if not self.has_landed:
            set_enabled(self.character.ring, False)
            self.character.position += Vec3(0, FALLS_FROM * (1 - (max(falls_for, 0) / FALLING_TIME) ** 2), 0)


class IcarusOnCrete(Speaker):
    """There he only waits by the boat."""

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("icarus", ICARUS, LOOKS_AT_PALACE, on_talked, CRETE_ICARUS_TILE)
        self.character.body.find("**/broken_rod").hide()

    def name_for(self, quest: Quest) -> str:
        return "Ikaru"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        if quest.crete == "landed":
            return ICARUS_ON_CRETE
        return self.chat(ICARUS_READY if quest.is_free else ICARUS_WAITS_ON_CRETE)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        set_enabled(self.character, not is_gone("icarus", quest))
        self.character.has_no_signs = not self.character.enabled
        super().refresh(player, quest, is_hunted)

from collections.abc import Callable

from ursina import Vec3, time

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import (
    ICARUS, ICARUS_GETS_FEATHERS, ICARUS_GETS_WAX, ICARUS_LATER, ICARUS_MEETS, ICARUS_WAITS, ICARUS_WAITS_FOR_WAX, Conversation,
)
from client.world.bodies import loop
from client.world.cleanup import set_enabled
from client.world.effects import STEP_DUST, Flying
from client.world.feathers import FallingLeaves, PathFeathers
from client.world.shapes import to_3d
from client.world.sounds import sounds
from shared.forest import ICARUS_TILE
from shared.quests import Quest
from shared.units import distance

LOOKS_AT_PATH = (-0.35, 1)
FALLS_WHEN_NEARER = 6.5  # tiles
BRANCHES_HOLD, FALLING_TIME = 0.55, 0.80  # seconds: from the first crack, and in the air. See make_crack in tools/make_sounds.py
FALLS_FROM = 3.4  # tiles


class Icarus(Speaker):
    """The young man with wings. He falls out of a tree in front of the player, and then sits under it."""

    turns_to_player = False  # he does not stand up

    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("icarus", ICARUS, LOOKS_AT_PATH, on_talked)
        loop(self.character.body, "sit")
        self.character.acting = {"sit": 1.0}
        self.feathers = PathFeathers()
        self.cracked_for: float | None = None  # seconds since the first branch cracked; None = he is still in the tree
        self.has_landed = False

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
        return ICARUS_GETS_WAX if quest.brings_wax else self.chat(ICARUS_LATER)

    def is_near(self, player: Unit) -> bool:
        return self.has_landed and super().is_near(player)

    def forget(self) -> None:
        """Another player comes, and for them he is still in the tree."""
        self.stop_talking()
        self.times_chatted = 0
        self.cracked_for, self.has_landed = None, False

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if quest.has_met_icarus:
            self.has_landed = True
        elif self.cracked_for is not None:
            self.cracked_for += time.dt
        elif quest.seeks_icarus and player and distance(player.position, ICARUS_TILE) < FALLS_WHEN_NEARER:
            self.cracked_for = 0.0
            sounds.play("crack", to_3d(*ICARUS_TILE))
            FallingLeaves()
        falls_for = (self.cracked_for or 0) - BRANCHES_HOLD
        if falls_for >= FALLING_TIME and not self.has_landed:
            self.has_landed = True
            Flying(STEP_DUST, to_3d(*ICARUS_TILE, height=0.1))
        set_enabled(self.feathers, quest.knows_third_path)
        set_enabled(self.character, quest.knows_third_path and (self.has_landed or falls_for > 0))
        self.character.has_no_signs = not quest.has_met_icarus  # nobody knows his name yet
        super().refresh(player, quest, is_hunted)
        if not self.has_landed:
            set_enabled(self.character.ring, False)
            self.character.position += Vec3(0, FALLS_FROM * (1 - (max(falls_for, 0) / FALLING_TIME) ** 2), 0)

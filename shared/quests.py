"""The first task: taking the pitchfork and raking hay.

Every player has their own progress; the server checks and saves it.
"""
from dataclasses import dataclass, replace
from typing import Literal

from shared.units import distance
from shared.world import AITHRA_TILE, HAY_TILES, PITCHFORK_TILE, Tile

TALK_DISTANCE = 2.3  # tiles
RAKE_DISTANCE = 1.5
TAKE_DISTANCE = 1.5
STROKES_PER_PILE = 3  # with the pitchfork, until loose hay becomes a neat pile
STROKE_TIME = 1.2  # seconds

# new: has not talked to Aithra yet; fetching: she sent the player for the pitchfork;
# raking: gathers the hay; raked: has to tell Aithra; done: she knows.
Stage = Literal["new", "fetching", "raking", "raked", "done"]


@dataclass(frozen=True)
class HayQuest:
    stage: Stage = "new"
    strokes: tuple[int, ...] = (0,) * len(HAY_TILES)  # how many each pile already got

    @property
    def has_pitchfork(self) -> bool:
        return self.stage not in ("new", "fetching")

    def is_gathered(self, pile: int) -> bool:
        return self.strokes[pile] >= STROKES_PER_PILE

    @property
    def piles_gathered(self) -> int:
        return sum(self.is_gathered(pile) for pile in range(len(self.strokes)))

    def can_rake(self, pile: int) -> bool:
        return self.stage == "raking" and not self.is_gathered(pile)

    def after_stroke(self, pile: int) -> "HayQuest":
        strokes = tuple(count + (i == pile) for i, count in enumerate(self.strokes))
        quest = replace(self, strokes=strokes)
        return replace(quest, stage="raked") if quest.piles_gathered == len(HAY_TILES) else quest

    def after_talk(self) -> "HayQuest":
        """What changes when a conversation with Aithra ends."""
        next_stage = {"new": "fetching", "raked": "done"}.get(self.stage, self.stage)
        return replace(self, stage=next_stage)

    def after_taking_pitchfork(self) -> "HayQuest":
        return replace(self, stage="raking") if self.stage == "fetching" else self


def can_talk(tile: Tile) -> bool:
    return distance(tile, AITHRA_TILE) <= TALK_DISTANCE


def can_take_pitchfork(tile: Tile) -> bool:
    return distance(tile, PITCHFORK_TILE) <= TAKE_DISTANCE


def can_reach_pile(tile: Tile, pile: int) -> bool:
    return distance(tile, HAY_TILES[pile]) <= RAKE_DISTANCE

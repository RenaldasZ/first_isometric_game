"""The Minotaur as seen by this client. He runs like the bull, but does not slow down before the wall."""
from typing import Literal

from client.core.bull_unit import BullUnit
from shared.world import Tile


class MinotaurUnit(BullUnit):
    def __init__(self, *args, **more) -> None:
        super().__init__(*args, **more)
        self.act_name: Literal["hear", "break"] = "hear"  # what he did last, besides running
        self.acts_made = 0

    @property
    def body(self) -> frozenset[Tile]:
        return frozenset() if self.line else frozenset({self.tile})

    def act(self, name: Literal["hear", "break"], position: Tile, toward: Tile | None) -> None:
        """He stops and does this. The server knows better where he is."""
        self._steps.clear()
        self.line, self._is_dazed_next = None, False
        self.tile = position
        self.act_name = name
        self.acts_made += 1
        if toward:
            self._look_toward(toward)

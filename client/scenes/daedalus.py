"""The father of Icarus. He cuts stones behind the grate of the labyrinth, and the whole yard hears his hammer."""
from collections.abc import Callable

from ursina import clamp, time

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import DAEDALUS, DAEDALUS_MEETS, DAEDALUS_WAITS, Conversation
from client.world.bodies import show_moment
from client.world.cleanup import set_enabled
from client.world.mason_tools import make_chisel, make_hammer
from client.world.sounds import sounds
from shared.quests import Quest, is_gone

LOOKS_AT_STONE = (1, 0)
# See the keys in tools/daedalus_moves.py. In seconds.
HITS_AT = tuple((frame - 1) / 24 for frame in (14, 28, 42, 56))
WORK_LASTS, BREATH_LASTS = 96 / 24, 88 / 24
STOPS_IN, BOWS_IN = 0.45, 0.9
IS_WORKING = 0.9  # when so much of the movement is seen, the hammer reaches the chisel


class Daedalus(Speaker):
    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("daedalus", DAEDALUS, LOOKS_AT_STONE, on_talked)
        make_hammer(self.character.hand)
        make_chisel(self.character.other_hand)
        self._age = 0.0  # seconds; of his work, or of standing
        self._works, self._grief = 1.0, 0.0  # how much of each movement is seen

    def name_for(self, quest: Quest) -> str:
        return "Dedalu" if quest.has_met_daedalus else "vyru už grotų"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        return self.chat(DAEDALUS_WAITS) if quest.has_met_daedalus else DAEDALUS_MEETS

    @property
    def _is_sad(self) -> bool:
        """He has heard what the wings are made of."""
        return self.is_talking and self.window.conversation is DAEDALUS_MEETS and self.window.line_number == len(DAEDALUS_MEETS) - 1

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        """Call it every frame, also while nobody is near him."""
        set_enabled(self.character, not is_gone("daedalus", quest))
        if self.character.enabled:
            self._move()
        self.character.has_no_signs = not quest.has_met_daedalus or not self.character.enabled
        super().refresh(player, quest, is_hunted)

    def _move(self) -> None:
        if self._works == 0 and not self.is_talking:
            self._age = 0.0  # he begins with the hammer on the chisel
        before, self._age = self._age, self._age + time.dt
        self._works = clamp(self._works + (-time.dt if self.is_talking else time.dt) / STOPS_IN, 0, 1)
        self._grief = clamp(self._grief + (time.dt if self._is_sad else -time.dt) / BOWS_IN, 0, 1)
        self.character.acting = {"chisel": _smooth(self._works), "grieve": _smooth(self._grief), "listen": 1.0}
        body = self.character.body
        if self._works > 0:
            show_moment(body, "chisel", self._age % WORK_LASTS)
        if self._works < 1:
            for name in ("listen", "grieve"):
                show_moment(body, name, self._age % BREATH_LASTS)
        start = before - before % WORK_LASTS
        if self._works > IS_WORKING and any(before < start + lap + hit <= self._age for lap in (0, WORK_LASTS) for hit in HITS_AT):
            sounds.play("chisel", self.character.position)


def _smooth(part: float) -> float:
    return part * part * (3 - 2 * part)

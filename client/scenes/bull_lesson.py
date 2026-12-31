"""The lesson of Ariadne: what the player is told while the bull runs at them in the yard."""
from ursina import Vec3

from client.config import GOLD_COLOR, PLAYER_HURT_COLOR
from client.core.bull_unit import BullUnit
from client.core.unit import Unit
from client.world.health_bar import show_number
from client.world.leap_sign import LeapSign
from client.world.shapes import to_3d
from shared.bull_leap import BULL_GROUND, LATEST, is_time_to_leap
from shared.bull_yard import SAND
from shared.quests import LEAPS, Quest

MIDDLE = SAND[0] + SAND[2] / 2, SAND[1] + SAND[3] / 2


class BullLesson:
    def __init__(self) -> None:
        self._player: Unit | None = None  # whose counts are remembered
        self._seen = (0, 0, 0)
        self._leaps = 0
        self._was_hasty = False  # in this run
        self.has_just_learned = False  # and nobody has told the player yet
        self.sign: LeapSign | None = None

    def refresh(self, player: Unit | None, quest: Quest) -> None:
        """Tell why it did not work, or that it did."""
        if not player:
            return
        seen = player.hurries_made, player.tosses_made, player.leaps_made
        if player is not self._player:  # a new figure after a door or a lost connection
            self._player, self._seen, self._leaps = player, seen, quest.leaps
        hurried, tossed, leapt = (now > before for now, before in zip(seen, self._seen))
        self._seen = seen
        if hurried:
            self._was_hasty = True
            self._say(player, "Per anksti", PLAYER_HURT_COLOR)
        if tossed:
            if quest.has_met_ariadne and not self._was_hasty:
                self._say(player, "Per vėlai", PLAYER_HURT_COLOR)
            self._was_hasty = False
        if leapt:
            self._was_hasty = False
        if quest.leaps != self._leaps:
            self._leaps = quest.leaps
            self.has_just_learned = not quest.learns_leap
            self._say(player, f"{quest.leaps} / {LEAPS}", GOLD_COLOR)

    def show_sign(self, player: Unit | None, quest: Quest, bull: BullUnit | None) -> None:
        """Call it every frame, everywhere."""
        can_leap = player and player.is_alive and bull and quest.has_met_ariadne and not player.is_leaping and not player.is_down
        meets_in = None
        if can_leap and not self._was_hasty and bull.line and bull.run.is_at(player.position):
            meets_in = bull.run.meets_in(player.position, bull.runs_for)
        if meets_in is not None and not self.sign:
            self.sign = LeapSign()
        if self.sign:
            self.sign.show(player.position if player else (0, 0), meets_in)

    @staticmethod
    def _say(player: Unit, words: str, paint: str) -> None:
        show_number(to_3d(*player.position, height=2.9), words, paint, side=0, size=8)

    def hint(self, player: Unit, quest: Quest, bull: BullUnit | None) -> str:
        if not quest.has_met_ariadne or not bull or player.is_leaping or player.is_down:
            return ""
        if bull.line and bull.run.is_at(player.position):
            meets_in = bull.run.meets_in(player.position, bull.runs_for)
            if is_time_to_leap(meets_in):
                return "" if self._was_hasty else "Tarpas: šok!"
            return "Stovėk. Kai ratas pažaliuos, spausk tarpą" if meets_in > LATEST else ""
        if not quest.learns_leap:
            return ""
        if bull.line:
            return "Atsistok auksinėje juostoje"
        return "Stovėk smėlyje. Jautis pats pasileis į tave" if player.tile in BULL_GROUND else ""

    @staticmethod
    def place(player: Unit) -> Vec3 | None:
        """Where the player should stand; None = already there."""
        return None if player.tile in BULL_GROUND else to_3d(*MIDDLE, height=1.5)

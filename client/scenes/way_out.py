"""The thread leads everybody out of the labyrinth. The way back is not played: it gets dark, and they stand before the palace."""
from client.scenes.passage import Passage
from shared.quests import Quest


class WayOut(Passage):
    dark_time = 4.5
    words = {"crete": "Siūlas išveda visus..."}

    def begin(self, quest: Quest) -> None:
        """Theseus has just said the last words."""
        if quest.leads_out and not self.is_under_way:
            self._set_off("crete")

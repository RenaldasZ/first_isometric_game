"""The father of the player. He comes out of the dark hall when Amphitrite has given the ring."""
from collections.abc import Callable

from ursina import Vec3, clamp, time

from client.core.unit import Unit
from client.scenes.speaker import Speaker
from client.story.conversations import POSEIDON, POSEIDON_MEETS, POSEIDON_WAITS, Conversation
from client.world.cleanup import set_enabled
from shared.quests import Quest, RingTask, talk_distance

LOOKS_AT_ROAD = (0, 1)
WAITS_FOR = 0.8  # seconds before he is seen
COMES_FROM = 6.2  # tiles behind the gate, in the dark
WALKS = 1.15  # tiles per second
SLOWS_DOWN = 0.9  # tiles before the end
DARK, LIGHT = 5.6, 1.2  # tiles from the gate, where he is black, and where all the light reaches him
VIEW = 7.4  # tiles from top to bottom


class Poseidon(Speaker):
    def __init__(self, on_talked: Callable[[], object]) -> None:
        super().__init__("poseidon", POSEIDON, LOOKS_AT_ROAD, on_talked)
        self.left: float | None = None  # tiles to go; None = he stands before the gate
        self._waited = 0.0
        self._seen_ring: RingTask | None = None  # what the player had in the last frame
        self._is_first_talk = False

    def name_for(self, quest: Quest) -> str:
        return "Poseidonu" if quest.awaits_poseidon else "tėvu"

    def choose_words(self, player: Unit, quest: Quest, is_hunted: bool) -> Conversation:
        return POSEIDON_MEETS if quest.awaits_poseidon else self.chat(POSEIDON_WAITS)

    @property
    def is_coming(self) -> bool:
        return self.left is not None

    @property
    def is_talking(self) -> bool:
        return super().is_talking or self.is_coming

    @property
    def is_on(self) -> bool:
        """Does the camera watch him?"""
        return self.is_coming or self.window is not None and self._is_first_talk

    view = VIEW

    def looks_at(self, player: Unit) -> tuple[float, float]:
        """Both are seen above the words."""
        (x, y), (his_x, his_y) = player.position, self.unit.position
        return his_x + (x - his_x) * 0.4 + 0.3, his_y + (y - his_y) * 0.4 + 0.3

    def talk(self, player: Unit, quest: Quest, is_hunted: bool) -> None:
        self._is_first_talk = quest.awaits_poseidon
        super().talk(player, quest, is_hunted)

    def refresh(self, player: Unit | None, quest: Quest, is_hunted: bool) -> None:
        if self._seen_ring == "none" and quest.awaits_poseidon:
            self.left, self._waited = COMES_FROM, 0.0
        self._seen_ring = quest.ring
        self.reach = talk_distance("poseidon", quest)
        is_here = quest.ring != "none" and (not self.is_coming or self._waited >= WAITS_FOR)
        set_enabled(self.character, is_here)
        self.character.has_no_signs = not is_here or self.is_coming or self.is_on
        if self.is_coming and player and not self.is_near(player):
            self._arrive()  # after a lost connection the player starts again far from here
        if self.is_coming:
            self._walk()
            if not self.is_coming and player and player.is_alive:
                self.talk(player, quest, is_hunted)
        super().refresh(player, quest, is_hunted)
        if self.is_coming:
            set_enabled(self.character.ring, False)  # it would shine in the dark

    def _walk(self) -> None:
        self._waited += time.dt
        if self._waited < WAITS_FOR:
            return
        speed = WALKS * clamp(self.left / SLOWS_DOWN, 0.25, 1)
        self.left -= speed * time.dt
        self.character.led_pace = speed / self.unit.stats.speed
        if self.left <= 0:
            self._arrive()
        away = self.left or 0.0
        self.character.castaway.drift = Vec3(0, 0, away)
        light = 0.03 + 0.97 * clamp((DARK - away) / (DARK - LIGHT), 0, 1) ** 1.5
        self.character.setColorScale(light, light, light, 1)

    def _arrive(self) -> None:
        self.left = None
        self.character.led_pace = None
        self.character.castaway.drift = Vec3(0, 0, 0)
        self.character.setColorScale(1, 1, 1, 1)

    def forget(self) -> None:
        """Another player comes, who may have never seen him."""
        self._arrive()
        self.stop_talking()
        self.times_chatted, self._seen_ring = 0, None

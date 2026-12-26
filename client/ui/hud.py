from ursina import Entity, Text, Vec3, camera, color, window

from client.config import GOLD_COLOR, HP_COLOR
from client.core.state import GameState
from client.story.tasks import TITLE, task_text
from client.world.cleanup import set_enabled

HP_BAR_SIZE = (0.5, 0.035)
TASK_SIZE = (0.50, 0.085)
HELP = (
    "WASD: eiti     Pelė: eiti, pulti, kalbėtis     Tarpas: pulti     "
    "E: kalbėtis, imti, dirbti     Ratukas: priartinti"
)


class Hud(Entity):
    """What is always on the screen during the game. It fits the shape of the window it was made for."""

    def __init__(self) -> None:
        super().__init__(parent=camera.ui)
        self.aspect_ratio = window.aspect_ratio
        top = window.top_left + Vec3(0.02, -0.02, 0)
        self._panel(top, (0.36, 0.075))
        self._status = Text(parent=self, position=top + Vec3(0.012, -0.012, 0))

        corner = window.top_right + Vec3(-0.02 - TASK_SIZE[0], -0.02, 0)
        self._task_panel = self._panel(corner, TASK_SIZE)
        self._task_title = Text(
            TITLE, parent=self, position=corner + Vec3(0.015, -0.012, 0), color=color.hex(GOLD_COLOR)
        )
        self._task = Text(parent=self, position=corner + Vec3(0.015, -0.045, 0))

        bottom = window.bottom_left + Vec3(0.02, 0.065, 0)
        text = Text(HELP, parent=self, position=bottom + Vec3(0.012, -0.012, 0))
        self._panel(bottom, (text.width + 0.024, 0.045))

        left = Vec3(-HP_BAR_SIZE[0] / 2, -0.37, 0)
        self._panel(left + Vec3(-0.006, 0.006 + HP_BAR_SIZE[1] / 2, 0),
                    (HP_BAR_SIZE[0] + 0.012, HP_BAR_SIZE[1] + 0.012))
        self._hp_fill = Entity(
            parent=self, model="quad", color=color.hex(HP_COLOR), origin=(-0.5, 0),
            position=left, scale=HP_BAR_SIZE,
        )
        self._hp_text = Text(parent=self, origin=(0, 0), position=(0, left.y, -1))
        self._food = self._make_food(Vec3(HP_BAR_SIZE[0] / 2 + 0.03, left.y, 0))
        self._hint = Text(parent=self, origin=(0, 0), position=(0, -0.30, -1), scale=1.2)
        self._message = Text(parent=self, origin=(0, 0), position=(0, 0.2, -1), scale=2.2)

    def show(self, is_connected: bool, state: GameState, hint: str = "") -> None:
        self._set(self._hint, hint)
        set_enabled(self._food, state.quest.has_food)
        task = task_text(state.quest)
        self._set(self._task, task)
        self._task_panel.enabled = self._task_title.enabled = bool(task)
        self._set(
            self._status,
            f"Prisijungta\nŽaidėjų: {state.player_count}" if is_connected
            else "Jungiamasi prie serverio...",
        )
        player = state.player
        if player:
            share = player.hp / player.stats.max_hp
            self._hp_fill.scale_x = HP_BAR_SIZE[0] * share
            self._hp_fill.enabled = player.is_alive
            self._set(self._hp_text, f"HP {player.hp} / {player.stats.max_hp}")
            self._set(self._message, "" if player.is_alive else "Žuvai! Tuoj atgimsi...")

    def _make_food(self, left: Vec3) -> Entity:
        """The bundle from Aithra: a tied piece of cloth, and the key that eats what is inside."""
        food = Entity(parent=self, position=left)
        Entity(parent=food, model="quad", color=color.rgba(0, 0, 0, 0.45), origin=(-0.5, 0), z=1,
               scale=(0.255, HP_BAR_SIZE[1] + 0.022))
        cloth, shade = color.rgba(0.80, 0.70, 0.52, 1), color.rgba(0.58, 0.47, 0.32, 1)
        for side in (-1, 1):  # the ends of the knot
            Entity(parent=food, model="circle", color=cloth, position=(0.03 + side * 0.009, 0.016, 0),
                   scale=(0.018, 0.009), rotation_z=side * -35)
        Entity(parent=food, model="circle", color=cloth, position=(0.03, -0.005, -0.1), scale=(0.040, 0.032))
        Entity(parent=food, model="circle", color=shade, position=(0.03, 0.010, -0.2), scale=(0.012, 0.008))
        Text("F: duona ir sūris", parent=food, origin=(-0.5, 0), position=(0.062, 0, -0.1))
        return food

    def _panel(self, corner: Vec3, size: tuple[float, float]) -> Entity:
        """A dark see-through background, so text is readable over sand and sea alike."""
        return Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45),
            origin=(-0.5, 0.5), position=corner + Vec3(0, 0, 1), scale=size,
        )

    @staticmethod
    def _set(label: Text, text: str) -> None:
        if text != label.text:
            label.text = text

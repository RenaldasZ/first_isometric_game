from ursina import Entity, Text, Vec3, camera, color, window

from client.config import GOLD_COLOR, HP_COLOR
from client.core.state import GameState
from client.story.tasks import TITLE, task_text
from client.ui.lettering import TITLE_FONT, shrink_to_fit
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
        self._panel(top, (0.36, 0.085))
        self._status = Text(parent=self, position=top + Vec3(0.012, -0.010, 0), line_height=1.15)

        corner = window.top_right + Vec3(-0.02 - TASK_SIZE[0], -0.02, 0)
        self._task_panel = self._panel(corner, TASK_SIZE)
        self._task_title = Text(
            TITLE, parent=self, position=corner + Vec3(0.015, -0.010, 0), color=color.hex(GOLD_COLOR),
            scale=0.9, font=TITLE_FONT,
        )
        self._task = Text(parent=self, position=corner + Vec3(0.015, -0.045, 0))

        bottom = window.bottom_left + Vec3(0.02, 0.065, 0)
        text = Text(HELP, parent=self, position=bottom + Vec3(0.012, -0.008, 0))
        shrink_to_fit(text, window.aspect_ratio - 0.064)
        self._panel(bottom, (text.width * text.scale_x + 0.024, 0.045))

        left = Vec3(-HP_BAR_SIZE[0] / 2, -0.37, 0)
        self._life = Entity(parent=self)  # everything about HP
        back = self._panel(left + Vec3(-0.006, 0.006 + HP_BAR_SIZE[1] / 2, 0),
                           (HP_BAR_SIZE[0] + 0.012, HP_BAR_SIZE[1] + 0.012))
        back.parent = self._life
        self._hp_fill = Entity(
            parent=self._life, model="quad", color=color.hex(HP_COLOR), origin=(-0.5, 0),
            position=left, scale=HP_BAR_SIZE,
        )
        self._hp_text = Text(
            parent=self._life, origin=(0, 0), position=(0, left.y, -1), scale=0.9, font=TITLE_FONT
        )
        self._food = self._make_food(Vec3(HP_BAR_SIZE[0] / 2 + 0.03, left.y, 0))
        self._hint = Text(parent=self, origin=(0, 0), position=(0, -0.30, -1), scale=1.2)
        self._hint_back = self._strip(self._hint)
        self._message = Text(parent=self, origin=(0, 0), position=(0, 0.2, -1), scale=1.9, font=TITLE_FONT)
        self._message_back = self._strip(self._message)

    def show(self, is_connected: bool, state: GameState, hint: str, is_talking: bool) -> None:
        self._set(self._hint, hint, self._hint_back)
        set_enabled(self._life, not is_talking)  # the conversation needs this place
        set_enabled(self._food, state.quest.has_food and not is_talking)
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
            self._set(self._message, "" if player.is_alive else "Žuvai! Tuoj atgimsi...",
                      self._message_back)

    def _make_food(self, left: Vec3) -> Entity:
        """The bundle from Aithra: a tied piece of cloth, and the key that eats what is inside."""
        food = Entity(parent=self, position=left)
        cloth, shade = color.rgba(0.80, 0.70, 0.52, 1), color.rgba(0.58, 0.47, 0.32, 1)
        for side in (-1, 1):  # the ends of the knot
            Entity(parent=food, model="circle", color=cloth, position=(0.03 + side * 0.009, 0.016, 0),
                   scale=(0.018, 0.009), rotation_z=side * -35)
        Entity(parent=food, model="circle", color=cloth, position=(0.03, -0.005, -0.1), scale=(0.040, 0.032))
        Entity(parent=food, model="circle", color=shade, position=(0.03, 0.010, -0.2), scale=(0.012, 0.008))
        text = Text("F: duona ir sūris", parent=food, origin=(-0.5, 0), position=(0.062, 0, -0.1))
        Entity(parent=food, model="quad", color=color.rgba(0, 0, 0, 0.45), origin=(-0.5, 0), z=1,
               scale=(text.x + text.width + 0.012, HP_BAR_SIZE[1] + 0.022))
        return food

    def _panel(self, corner: Vec3, size: tuple[float, float]) -> Entity:
        """A dark see-through background, so text is readable over sand and sea alike."""
        return Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45),
            origin=(-0.5, 0.5), position=corner + Vec3(0, 0, 1), scale=size,
        )

    def _strip(self, label: Text) -> Entity:
        """A dark background as long as the text in the middle of the screen."""
        return Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45),
            position=(label.x, label.y, 0), enabled=False,
        )

    @staticmethod
    def _set(label: Text, text: str, strip: Entity | None = None) -> None:
        if text == label.text:
            return
        label.text = text
        if strip:
            strip.enabled = bool(text)
            strip.scale = (label.width * label.scale_x + 0.04, label.height * label.scale_y + 0.014)

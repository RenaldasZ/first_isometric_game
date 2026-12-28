"""What the windows before the game have in common: a character on the shore and a panel beside it."""
from collections.abc import Callable

from ursina import Button, Entity, Text, Vec3, camera, color, window

from client.config import GOLD_COLOR, LOCAL_PLAYER_COLOR
from client.core.unit import Unit
from client.ui.lettering import TEXT_FONT, TITLE_FONT, shrink_to_fit
from client.world.character import Character
from client.world.cleanup import destroy_all
from client.world.shapes import to_3d
from shared.profile import Profile
from shared.units import Weapon
from shared.world import SPAWN_TILE

PANEL_SIZE = (0.80, 0.90)
LEFT = -0.35  # where the contents of the panel start
CONTENT_WIDTH = 0.70
PANEL_COLOR = color.rgba(0.05, 0.04, 0.03, 0.82)
BUTTON_COLOR = color.rgba(0.30, 0.25, 0.19, 1)
FRAME_COLOR = color.rgba(0.42, 0.36, 0.29, 1)
QUIET_COLOR = color.rgba(0.80, 0.76, 0.68, 1)
ERROR_COLOR = color.rgba(1, 0.45, 0.35, 1)


class CharacterPanel(Entity):
    ZOOM = 2.7  # map tiles visible from top to bottom
    LOOKS_AT = SPAWN_TILE

    def __init__(self) -> None:
        super().__init__(parent=camera.ui)
        self.page: Entity | None = None
        self.preview: Character | None = None
        self.shown_profile: Profile | None = None
        self.turns = 0  # how many times the player turned the preview by a quarter

        Entity(parent=self, model="quad", color=PANEL_COLOR, scale=PANEL_SIZE, z=1)
        self.error = Text(
            "", parent=self, position=(LEFT, -0.30, -0.2), scale=0.95, color=ERROR_COLOR
        )
        self.turn_button = Button(
            text="Pasukti", parent=self, scale=(0.2, 0.06), color=PANEL_COLOR, on_click=self._turn
        )
        camera.fov = self.ZOOM
        self._fit_window()

    def _fit_window(self) -> None:
        """The panel is at the right edge, the character in the middle of the space left of it."""
        self.aspect_ratio = window.aspect_ratio
        self.x = window.right.x - 0.44
        free_space = (window.left.x + self.x - PANEL_SIZE[0] / 2) / 2
        camera.position = (
            to_3d(*self.LOOKS_AT, height=0.95) - camera.forward * 60 - camera.right * free_space * self.ZOOM
        )
        self.turn_button.position = (free_space - self.x, -0.41)

    def update(self) -> None:
        if self.aspect_ratio != window.aspect_ratio:
            self._fit_window()
        if self.preview:
            self.preview.refresh()

    def remove(self) -> None:
        if self.preview:
            self.preview.remove()
        destroy_all(self)

    def show_preview(self, profile: Profile, weapon: Weapon | None = None) -> None:
        if profile == self.shown_profile:
            return
        self.shown_profile = profile
        if self.preview:
            self.preview.remove()
        unit = Unit(SPAWN_TILE, profile=profile, weapon=weapon)
        # At the camera, but a little aside with blades, which cannot be seen from the front.
        x, y = (1, 0.1) if weapon in ("axe", "swords") else (1, 1)
        for _ in range(self.turns):
            x, y = -y, x
        unit.looks_toward = (x, y)
        self.preview = Character(unit, LOCAL_PLAYER_COLOR)
        if self.preview.name_tag:  # not needed, the panel shows the name
            self.preview.name_tag.remove()
            self.preview.name_tag = None
        self.preview.refresh()

    def show_error(self, text: str) -> None:
        self.error.text = text
        self.error.color = ERROR_COLOR

    def show_news(self, text: str) -> None:
        """Good news, at the same place as errors."""
        self.error.text = text
        self.error.color = color.hex(GOLD_COLOR)

    def _turn(self) -> None:
        self.turns += 1
        x, y = self.preview.unit.looks_toward
        self.preview.unit.looks_toward = (-y, x)  # a quarter of a circle

    # --- Pieces of a page ---

    def new_page(self) -> None:
        if self.page:
            destroy_all(self.page)
        self.page = Entity(parent=self)
        self.show_error("")

    def say(self, words: str, speaker: str = "Aitra") -> None:
        self.text(speaker, 0.40, 1.0, color.hex(GOLD_COLOR), font=TITLE_FONT)
        self.text(words, 0.36, 1.4)

    def text(
        self, text: str, y: float, scale: float = 1.0, text_color=color.white, x: float = LEFT,
        width: float = CONTENT_WIDTH, font: str = TEXT_FONT,
    ) -> Text:
        label = Text(
            text, parent=self.page, position=(x, y, -0.2), scale=scale, color=text_color, font=font
        )
        shrink_to_fit(label, width)
        return label

    def label(self, text: str, y: float) -> None:
        self.text(text, y + 0.006, 0.9, QUIET_COLOR)

    def button(
        self, text: str, position: tuple[float, float], size: tuple[float, float],
        on_click: Callable[[], None], is_main: bool = False,
    ) -> Button:
        return Button(
            text=text, parent=self.page, position=position, scale=size, on_click=on_click,
            color=color.hex(GOLD_COLOR) if is_main else BUTTON_COLOR,
            text_color=color.black if is_main else color.white,
        )

    def option(
        self, text: str, position: tuple[float, float], size: tuple[float, float],
        is_chosen: bool, on_click: Callable[[], None], option_color=BUTTON_COLOR,
    ) -> Button:
        """A button with a frame around it: a thick golden one if it is chosen."""
        border = 0.012 if is_chosen else 0.004
        Entity(
            parent=self.page, model="quad", color=color.hex(GOLD_COLOR) if is_chosen else FRAME_COLOR,
            position=Vec3(*position, 0.1), scale=(size[0] + border, size[1] + border),
        )
        return Button(
            text=text, parent=self.page, position=position, scale=size, on_click=on_click,
            color=option_color, radius=0,
        )

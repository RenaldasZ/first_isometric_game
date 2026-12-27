"""The first scene of the story: Aithra finds you in a basket. Here the player makes a character."""
from collections.abc import Callable
from dataclasses import replace

from ursina import Entity, Text, color

from client.config import GOLD_COLOR
from client.ui.character_panel import LEFT, QUIET_COLOR, CharacterPanel
from client.ui.lettering import TITLE_FONT, shrink_to_fit, title_font
from client.world.looks import CLOTH_COLORS, HAIR_COLORS, SKIN_COLORS
from shared.profile import (
    NAME_LENGTH, Gender, HairStyle, Keepsake, Profile, is_good_name, is_name_character,
)
from shared.units import STATS, stats_of

GENDERS: dict[Gender, str] = {"male": "Vaikinas", "female": "Mergina"}
HAIR_STYLES: dict[Gender, dict[HairStyle, str]] = {
    "male": {"short": "Trumpi", "long": "Ilgi"},
    "female": {"short": "Uodega", "long": "Palaidi"},
}
KEEPSAKES: dict[Keepsake, tuple[str, str]] = {
    "shell": ("Kriauklė", "„Girdėsi tai, ko kiti negirdi.“"),
    "anchor": ("Inkaro skeveldra", "„Sunkus daiktas tokioms mažoms rankoms.“"),
    "feather": ("Žuvėdros plunksna", "„Tavęs niekas nesugaus.“"),
}


def _bonus_text(keepsake: Keepsake) -> str:
    """Made from the real numbers, so it stays true when the balance changes."""
    before, after = STATS["player"], stats_of("player", Profile("", keepsake=keepsake))
    match keepsake:
        case "shell":
            return f"Greičiau gyja žaizdos: {after.healing} HP per sekundę, ne {before.healing}"
        case "anchor":
            return f"Daugiau gyvybių: {after.max_hp} HP, ne {before.max_hp}"
        case "feather":
            return f"Greitesnis žingsnis: +{round((after.speed / before.speed - 1) * 100)} %"


class NameField(Entity):
    """A line where the player types the name."""

    def __init__(self, parent: Entity, y: float, name: str, on_change: Callable[[str], None]) -> None:
        super().__init__(parent=parent)
        self.name_text = name
        self.on_change = on_change
        Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.6), origin=(-0.5, 0),
            position=(LEFT, y), scale=(0.70, 0.07),
        )
        self.label = Text(parent=self, position=(LEFT + 0.02, y, -0.1), origin=(-0.5, 0), scale=1.4)
        self._show()

    def text_input(self, character: str) -> None:
        """Ursina calls this for every typed character, Lithuanian letters too."""
        if is_name_character(character) and len(self.name_text) < NAME_LENGTH[1]:
            self._change(self.name_text + character)

    def input(self, key: str) -> None:
        if key in ("backspace", "backspace hold"):
            self._change(self.name_text[:-1])

    def _change(self, name: str) -> None:
        self.name_text = name
        self._show()
        self.on_change(name.strip())

    def _show(self) -> None:
        self.label.font = title_font(self.name_text)
        self.label.text = self.name_text + "|"
        self.label.scale = 1.4
        shrink_to_fit(self.label, 0.66)


class CharacterCreator(CharacterPanel):
    """Three pages: looks, the thing in the basket, the name. The character stands beside them."""

    def __init__(
        self, on_finish: Callable[[Profile], None], on_leave: Callable[[], None] | None
    ) -> None:
        """on_leave is what "back" does on the first page; None means there is nowhere to go."""
        super().__init__()
        self.on_finish = on_finish
        self.on_leave = on_leave
        self.profile = Profile("")
        self.is_waiting = False  # for the server to accept the character
        self.pages = [self._show_looks, self._show_keepsakes, self._show_name]
        self.page_number = 0
        self.show_preview(self.profile)
        self._show_page()

    def input(self, key: str) -> None:
        if key == "enter":
            self._go_on()

    def refuse(self, reason: str) -> None:
        """The server did not accept the character."""
        self.is_waiting = False
        self.show_error(reason)

    # --- Moving between the pages ---

    def _choose(self, **choice: str) -> None:
        self.profile = replace(self.profile, **choice)
        self.show_preview(self.profile)
        self._show_page()

    def _go_on(self) -> None:
        if self.is_waiting:
            return
        if self.page_number < len(self.pages) - 1:
            self.page_number += 1
            self._show_page()
        elif is_good_name(self.profile.name):
            self.is_waiting = True
            self.show_error("")
            self.on_finish(self.profile)

    def _go_back(self) -> None:
        if self.is_waiting:
            return
        if self.page_number > 0:
            self.page_number -= 1
            self._show_page()
        elif self.on_leave:
            self.on_leave()

    def _show_page(self) -> None:
        self.new_page()
        self.pages[self.page_number]()
        if self.page_number > 0 or self.on_leave:
            self.button("Atgal", (-0.23, -0.38), (0.24, 0.07), self._go_back)

    # --- The pages ---

    def _show_looks(self) -> None:
        found = "Dar vienas" if self.profile.gender == "male" else "Dar viena"
        self.say(f"{found}...\nNa, parodyk, koks tavo veidelis.")
        self._choice_row(0.225, "gender", GENDERS)
        self.label("Plaukai", 0.17)
        self._choice_row(0.11, "hair_style", HAIR_STYLES[self.profile.gender])
        self._color_row("Plaukų spalva", 0.04, "hair_color", HAIR_COLORS)
        self._color_row("Oda", -0.09, "skin", SKIN_COLORS)
        self._color_row("Tunika", -0.22, "cloth", CLOTH_COLORS)
        self.button("Toliau", (0.23, -0.38), (0.24, 0.07), self._go_on, is_main=True)

    def _show_keepsakes(self) -> None:
        self.say("O kas čia, tavo saujelėje?\nJūra nieko neatneša be reikalo.")
        for i, (keepsake, (name, quote)) in enumerate(KEEPSAKES.items()):
            y = 0.12 - i * 0.155
            self.option(
                "", (0, y), (0.70, 0.135), self.profile.keepsake == keepsake,
                lambda k=keepsake: self._choose(keepsake=k),
            )
            x = LEFT + 0.02
            self.text(name, y + 0.055, 1.1, x=x, font=TITLE_FONT)
            self.text(quote, y + 0.012, 0.9, QUIET_COLOR, x)
            self.text(_bonus_text(keepsake), y - 0.022, 0.9, color.hex(GOLD_COLOR), x)
        self.text("Rinkis ramiai: vėliau jis nulems dar kai ką.", -0.277, 0.9, QUIET_COLOR)
        self.button("Toliau", (0.23, -0.38), (0.24, 0.07), self._go_on, is_main=True)

    def _show_name(self) -> None:
        self.say("Reikia tau vardo.\nKuo tave vadinsim?")
        shortest, longest = NAME_LENGTH
        self.text(f"Nuo {shortest} iki {longest} raidžių", 0.04, 0.9, QUIET_COLOR)
        start = self.button("Pradėti", (0.23, -0.38), (0.24, 0.07), self._go_on, is_main=True)

        def change(name: str) -> None:
            self.profile = replace(self.profile, name=name)
            self.show_error("")
            start.alpha = start.text_entity.alpha = 1 if is_good_name(name) else 0.3

        NameField(self.page, 0.11, self.profile.name, change)
        change(self.profile.name)

    def _choice_row(self, y: float, field: str, names: dict) -> None:
        for i, (choice, name) in enumerate(names.items()):
            self.option(
                name, (LEFT + 0.10 + i * 0.22, y), (0.20, 0.06),
                getattr(self.profile, field) == choice,
                lambda c=choice: self._choose(**{field: c}),
            )

    def _color_row(self, label: str, y: float, field: str, colors: dict) -> None:
        self.label(label, y)
        for i, (name, light) in enumerate(colors.items()):
            # The amounts of light turned into a color of the screen.
            swatch = color.rgb(*(amount ** (1 / 2.2) for amount in light))
            self.option(
                "", (LEFT + 0.035 + i * 0.09, y - 0.06), (0.07, 0.06),
                getattr(self.profile, field) == name,
                lambda n=name: self._choose(**{field: n}), swatch,
            )

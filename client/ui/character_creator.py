"""The first scene of the story: Aithra finds you in a basket. Here the player makes a character."""
from collections.abc import Callable
from dataclasses import replace

from ursina import color

from client.config import GOLD_COLOR
from client.ui.character_panel import LEFT, QUIET_COLOR, CharacterPanel
from client.ui.lettering import TITLE_FONT
from client.ui.text_field import TextField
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


class CharacterCreator(CharacterPanel):
    """Three pages: looks, the thing in the basket, the name. The character stands beside them."""

    def __init__(
        self, on_finish: Callable[[Profile], None], on_leave: Callable[[], None], leave_text: str = "Atgal"
    ) -> None:
        """on_leave is what the left button does on the first page."""
        super().__init__()
        self.on_finish = on_finish
        self.on_leave = on_leave
        self.leave_text = leave_text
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
        else:
            self.on_leave()

    def _show_page(self) -> None:
        self.new_page()
        self.pages[self.page_number]()
        self.button(
            "Atgal" if self.page_number > 0 else self.leave_text, (-0.23, -0.38), (0.24, 0.07), self._go_back
        )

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
            self.profile = replace(self.profile, name=name.strip())
            self.show_error("")
            start.alpha = start.text_entity.alpha = 1 if is_good_name(self.profile.name) else 0.3

        TextField(self.page, LEFT, 0.11, longest, is_name_character, change, self.profile.name)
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

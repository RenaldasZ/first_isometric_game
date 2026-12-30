"""The first window for someone who already has characters."""
from collections.abc import Callable
from dataclasses import dataclass

from ursina import color

from client.config import GOLD_COLOR
from client.ui.character_creator import KEEPSAKES
from client.ui.character_panel import LEFT, QUIET_COLOR, CharacterPanel
from client.ui.lettering import title_font
from shared.profile import MAX_CHARACTERS, Profile
from shared.units import Weapon
from shared.world import PlaceName

ROW_HEIGHT = 0.12


@dataclass(frozen=True)
class CharacterInfo:
    """One of the player's characters, as described by the server."""

    id: str
    profile: Profile
    is_playing: bool  # in another window
    weapon: Weapon | None  # nobody has one at first
    level: int
    place: PlaceName

    @classmethod
    def from_message(cls, info: dict) -> "CharacterInfo":
        return cls(
            info["id"], Profile(**info["profile"]), info["is_playing"], info["weapon"], info["level"], info["place"],
        )


class CharacterList(CharacterPanel):
    """Click a character to play it. The one under the mouse stands on the shore."""

    def __init__(
        self,
        characters: list[CharacterInfo],
        on_play: Callable[[str], None],
        on_new: Callable[[], None],
        on_delete: Callable[[str], None],
        on_sign_out: Callable[[], None],
        on_change_password: Callable[[], None],
    ) -> None:
        super().__init__()
        self.characters = characters
        self.on_play = on_play
        self.on_new = on_new
        self.on_delete = on_delete
        self.on_sign_out = on_sign_out
        self.on_change_password = on_change_password
        self.show_preview(characters[0].profile, characters[0].weapon)
        self._show_list()

    def _show_list(self) -> None:
        self.new_page()
        self.say("Kas šįryt pabus prie jūros?", speaker="Sferijos sala")
        for i, character in enumerate(self.characters):
            self._show_row(character, 0.20 - i * (ROW_HEIGHT + 0.02))
        if len(self.characters) < MAX_CHARACTERS:
            y = 0.20 - len(self.characters) * (ROW_HEIGHT + 0.02)
            self.option("+ Naujas personažas", (0, y), (0.70, ROW_HEIGHT), False, self.on_new)
        self.button("Keisti slaptažodį", (-0.17, -0.38), (0.36, 0.07), self.on_change_password)
        self.button("Atsijungti", (0.23, -0.38), (0.24, 0.07), self.on_sign_out)

    def _show_row(self, character: CharacterInfo, y: float) -> None:
        profile = character.profile
        row = self.option(
            "", (-0.09, y), (0.52, ROW_HEIGHT), False, lambda: self.on_play(character.id)
        )
        row.on_mouse_enter = lambda: self.show_preview(profile, character.weapon)
        x = LEFT + 0.02
        self.text(profile.name, y + 0.040, 1.2, x=x, width=0.48, font=title_font(profile.name))
        if character.is_playing:
            self.text("Jau žaidžia kitame lange", y - 0.015, 0.9, QUIET_COLOR, x)
        else:
            about = f"{character.level} lygis · {KEEPSAKES[profile.keepsake][0]}"
            self.text(about, y - 0.015, 0.9, color.hex(GOLD_COLOR), x)
        self.option("Ištrinti", (0.265, y), (0.17, ROW_HEIGHT), False, lambda: self._ask(character))

    def _ask(self, character: CharacterInfo) -> None:
        """Deleting cannot be undone, so ask first."""
        self.show_preview(character.profile, character.weapon)
        self.new_page()
        self.say(f"Ar tikrai ištrinti personažą\n{character.profile.name}?", speaker="Palauk")
        self.text("Jo istorija dings visam laikui.", 0.20, 1.0, QUIET_COLOR)
        self.button("Ištrinti", (-0.20, -0.38), (0.30, 0.07), lambda: self.on_delete(character.id))
        self.button("Palikti", (0.20, -0.38), (0.30, 0.07), self._show_list, is_main=True)

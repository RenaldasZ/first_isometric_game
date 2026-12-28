"""Windows with a name and a password: the very first one, and the one that changes the password."""
from collections.abc import Callable

from ursina import Button

from client.ui.character_panel import LEFT, QUIET_COLOR, CharacterPanel
from client.ui.text_field import TextField
from shared.account import PASSWORD_LENGTH, is_easy_password, is_good_password
from shared.profile import NAME_LENGTH, is_good_name, is_name_character

FIELDS_TOP = 0.17
FIELD_HEIGHT = 0.135  # with its label
NEW_PASSWORD = f"Slaptažodis, bent {PASSWORD_LENGTH[0]} ženklai"
AGAIN = "Slaptažodis dar kartą"


class PasswordWindow(CharacterPanel):
    ZOOM = 13  # shows the whole shore
    LOOKS_AT = (3, 3)

    def __init__(self) -> None:
        super().__init__()
        self.turn_button.enabled = False  # nobody stands on the shore
        self.is_waiting = False  # for the server to answer
        self.is_shown = False  # the password, instead of dots
        self.fields: list[TextField] = []
        self.show_button: Button | None = None

    def input(self, key: str) -> None:
        if key == "enter":
            self._go_on()
        elif key == "tab" and self.fields:
            active = next(i for i, field in enumerate(self.fields) if field.is_active)
            self._activate((active + 1) % len(self.fields))

    def refuse(self, reason: str) -> None:
        self.is_waiting = False
        self.show_error(reason)

    def _start_page(self, words: str, hint: str) -> None:
        self.new_page()
        self.fields = []
        self.say(words, speaker="Sferijos sala")
        self.text(hint, 0.285, 0.9, QUIET_COLOR)
        self.show_button = self.button("", (0.20, -0.215), (0.30, 0.05), self._show_or_hide)
        self._name_show_button()

    def _add_field(
        self, label: str, longest: int = PASSWORD_LENGTH[1], accepts: Callable[[str], bool] | None = None,
        text: str = "",
    ) -> None:
        """Without `accepts`, it is a field for a password."""
        number = len(self.fields)
        y = FIELDS_TOP - number * FIELD_HEIGHT
        is_password = accepts is None
        self.label(label, y + 0.055)
        self.fields.append(TextField(
            self.page, LEFT, y - 0.02, longest, accepts or str.isprintable, on_change=lambda _: self.show_error(""),
            text=text, is_password=is_password, is_hidden=is_password and not self.is_shown,
            on_click=lambda: self._activate(number),
        ))

    def _activate(self, number: int) -> None:
        for i, field in enumerate(self.fields):
            field.activate(i == number)

    def _show_or_hide(self) -> None:
        self.is_shown = not self.is_shown
        for field in self.fields:
            if field.is_password:
                field.is_hidden = not self.is_shown
                field.show()
        self._name_show_button()

    def _name_show_button(self) -> None:
        self.show_button.text = "Slėpti slaptažodį" if self.is_shown else "Rodyti slaptažodį"

    def _go_on(self) -> None:
        if self.is_waiting:
            return
        problem = self._find_problem()
        self.show_error(problem or "")
        if not problem:
            self.show_news("Tikrinama...")
            self.is_waiting = True
            self._send()

    def _find_problem(self) -> str | None:
        """What is wrong with the text in the fields."""
        raise NotImplementedError

    def _send(self) -> None:
        raise NotImplementedError


def _problem_of_new_password(name: str, password: str, again: str) -> str | None:
    if not is_good_password(password):
        return f"Slaptažodis turi būti bent {PASSWORD_LENGTH[0]} ženklų."
    if is_easy_password(password, name):
        return "Šį slaptažodį per lengva atspėti. Sugalvok kitą."
    if password != again:
        return "Slaptažodžiai nesutampa. Įrašyk juos dar kartą."
    return None


class SignInWindow(PasswordWindow):
    """Sign in, or make an account. Later this computer remembers you."""

    def __init__(
        self, name: str, is_new: bool, old_characters: list[str],
        on_sign_in: Callable[[str, str], None], on_register: Callable[[str, str], None],
    ) -> None:
        """old_characters are the names of those that a new account would get."""
        super().__init__()
        self.old_characters = old_characters
        self.on_sign_in = on_sign_in
        self.on_register = on_register
        self.is_new = is_new  # makes an account, not signs in to an old one
        self._show_page(name)

    def _show_page(self, name: str) -> None:
        if not self.is_new:
            self._start_page("Sala tavęs laukia.", "Prisijunk savo paskyros vardu ir slaptažodžiu.")
        elif self.old_characters:
            self._start_page("Susikurk paskyrą.", "Prie jos prisijungs tavo personažai: " + ", ".join(self.old_characters))
        else:
            self._start_page("Susikurk paskyrą.", "Su ja savo personažus rasi iš bet kurio kompiuterio.")

        self._add_field("Paskyros vardas", NAME_LENGTH[1], is_name_character, name)
        self._add_field(NEW_PASSWORD if self.is_new else "Slaptažodis")
        if self.is_new:
            self._add_field(AGAIN)
        self._activate(1 if name else 0)
        self.button(
            "Jau turiu paskyrą" if self.is_new else "Nauja paskyra", (-0.17, -0.38), (0.36, 0.07), self._switch
        )
        self.button("Sukurti" if self.is_new else "Prisijungti", (0.21, -0.38), (0.28, 0.07), self._go_on, is_main=True)

    def _switch(self) -> None:
        if not self.is_waiting:
            self.is_new = not self.is_new
            self._show_page(self.fields[0].typed)

    def _find_problem(self) -> str | None:
        name, password = self.fields[0].typed.strip(), self.fields[1].typed
        if not is_good_name(name):
            return f"Vardas turi prasidėti raide ir būti {NAME_LENGTH[0]}–{NAME_LENGTH[1]} ženklų."
        if self.is_new:
            return _problem_of_new_password(name, password, self.fields[2].typed)
        return None if is_good_password(password) else "Vardas arba slaptažodis netinka."

    def _send(self) -> None:
        send = self.on_register if self.is_new else self.on_sign_in
        send(self.fields[0].typed.strip(), self.fields[1].typed)


class ChangePasswordWindow(PasswordWindow):
    def __init__(self, name: str, on_change: Callable[[str, str], None], on_leave: Callable[[], None]) -> None:
        """on_change gets the old password and the new one."""
        super().__init__()
        self.name = name
        self.on_change = on_change
        self.on_leave = on_leave
        self._start_page("Pakeisk slaptažodį.", f"Paskyra {name}. Kituose kompiuteriuose reikės prisijungti iš naujo.")
        self._add_field("Dabartinis slaptažodis")
        self._add_field(f"Naujas slaptažodis, bent {PASSWORD_LENGTH[0]} ženklai")
        self._add_field("Naujas slaptažodis dar kartą")
        self._activate(0)
        self.button("Atgal", (-0.23, -0.38), (0.24, 0.07), self._go_back)
        self.button("Pakeisti", (0.21, -0.38), (0.28, 0.07), self._go_on, is_main=True)

    def input(self, key: str) -> None:
        if key == "escape":
            self._go_back()
        else:
            super().input(key)

    def _go_back(self) -> None:
        if not self.is_waiting:
            self.on_leave()

    def _find_problem(self) -> str | None:
        old, new, again = (field.typed for field in self.fields)
        if not is_good_password(old):
            return "Dabartinis slaptažodis netinka."
        if old == new:
            return "Naujas slaptažodis toks pat kaip senas."
        return _problem_of_new_password(self.name, new, again)

    def _send(self) -> None:
        self.on_change(self.fields[0].typed, self.fields[1].typed)

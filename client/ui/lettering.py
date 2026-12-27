"""The fonts of the game, and keeping text inside its window."""
from ursina import Text, application

from client.config import FONTS

TEXT_FONT = "Alegreya.ttf"  # like in a book: for everything that has to be read
TITLE_FONT = "Cinzel.ttf"  # like carved in stone: for names, titles and numbers
LAST_TITLE_LETTER = "ž"  # the title font has Latin letters only, and this is the last one of them
TEXT_SIZE = 0.029  # the letters of these fonts are smaller than those of the usual Ursina font


def load_fonts() -> None:
    """Call before making any text."""
    application.fonts_folder = FONTS
    Text.default_font = TEXT_FONT
    Text.size = TEXT_SIZE


def title_font(text: str) -> str:
    """A player's name can have any letters, for example Greek ones; the text font knows more of them."""
    return TITLE_FONT if all(letter <= LAST_TITLE_LETTER for letter in text) else TEXT_FONT


def write_wrapped(label: Text, words: str, width: float) -> None:
    """Show the words in as many lines as it takes to stay within the width."""
    lines = [""]
    for word in words.split():
        longer = f"{lines[-1]} {word}".strip()
        label.text = longer
        if lines[-1] and label.width * label.scale_x > width:
            lines.append(word)
        else:
            lines[-1] = longer
    label.text = "\n".join(lines)


def shrink_to_fit(label: Text, width: float) -> None:
    """Make the letters smaller if the text is too long for its place."""
    now = label.width * label.scale_x
    if now > width:
        label.scale *= width / now

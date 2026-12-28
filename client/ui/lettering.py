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
    for word in _break_long_words(label, words.split(), width):
        longer = f"{lines[-1]} {word}".strip()
        label.text = longer
        if lines[-1] and label.width * label.scale_x > width:
            lines.append(word)
        else:
            lines[-1] = longer
    label.text = "\n".join(lines)


def _break_long_words(label: Text, words: list[str], width: float) -> list[str]:
    """Something like "aaaaaaaaaaaa..." that is longer than a line has to be cut."""
    pieces = []
    for word in words:
        label.text = word
        length = max(1, int(len(word) * min(1, width / max(0.001, label.width * label.scale_x)) * 0.9))
        is_short = label.width * label.scale_x <= width
        pieces += [word] if is_short else [word[i:i + length] for i in range(0, len(word), length)]
    return pieces


def shrink_to_fit(label: Text, width: float) -> None:
    """Make the letters smaller if the text is too long for its place."""
    now = label.width * label.scale_x
    if now > width:
        label.scale *= width / now

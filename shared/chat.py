"""The rules for messages that players write to each other. Both sides check them."""
from collections import deque

MESSAGE_LENGTH = 120  # characters
MOST, WITHIN = 5, 10.0  # messages in so many seconds


def clean_message(text: str) -> str:
    """Without extra spaces and characters that cannot be seen. Empty if there is nothing to say."""
    words = " ".join(text.split())
    return "".join(character for character in words if character.isprintable())[:MESSAGE_LENGTH].strip()


class Patience:
    """Nobody can fill the screens of others with messages."""

    def __init__(self, within: float = WITHIN) -> None:
        self._within = within
        self._times: deque[float] = deque(maxlen=MOST)

    def allows(self, now: float) -> bool:
        """If it does, the message counts."""
        if len(self._times) == MOST and now - self._times[0] < self._within:
            return False
        self._times.append(now)
        return True

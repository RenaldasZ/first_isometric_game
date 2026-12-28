"""What this computer remembers, so that you do not have to type the password every time."""
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from client.config import SERVER_URL

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SignIn:
    """The password itself is never saved, only the secret key that the server gave for it."""

    name: str
    key: str | None = None  # None after signing out


class SavedKeys:
    """Every server has its own key: another one must not see it."""

    def __init__(self, path: Path, server: str) -> None:
        self._path = path
        self._server = server
        # Only the server on this computer has characters from the time before accounts.
        self.old_key = _read_old_key(path.with_suffix(".key")) if server == SERVER_URL else None

    @property
    def sign_in(self) -> SignIn | None:
        """None if nobody has signed in to this server yet."""
        saved = self._read().get(self._server)
        return SignIn(**saved) if saved else None

    def save(self, sign_in: SignIn) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        everything = {**self._read(), self._server: asdict(sign_in)}
        self._path.write_text(json.dumps(everything, ensure_ascii=False, indent=2), encoding="utf-8")

    def _read(self) -> dict:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except ValueError:
            logger.warning("Could not read %s, so you have to sign in again", self._path)
            return {}


def _read_old_key(path: Path) -> str | None:
    """Before there were accounts, this file told whose characters to show. A new account gets them."""
    return path.read_text(encoding="utf-8").strip() or None if path.exists() else None

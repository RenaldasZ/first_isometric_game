import secrets
from pathlib import Path


def load_key(path: Path) -> str:
    """The secret that tells the server whose characters to show. Made on the first start.

    Whoever has this file can play your characters, and without it you cannot reach them.
    """
    if not path.exists() or not path.read_text(encoding="utf-8").strip():  # an empty file is no key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(32), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()

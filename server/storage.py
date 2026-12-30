"""Remembers all accounts and characters, also after the server is turned off. They are kept in one file."""
import hashlib
import json
import logging
import secrets
import sqlite3
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from shared.levels import CYCLOPS_XP, PILE_XP, VEGETABLE_XP
from shared.profile import MAX_CHARACTERS, Profile
from shared.quests import Quest

logger = logging.getLogger(__name__)

MOST_KEYS = 10  # computers that remember the same account

IN_MEMORY = ":memory:"  # instead of a file: forgotten when the program ends, good for tests

_profile_parser = TypeAdapter(Profile)
_quest_parser = TypeAdapter(Quest)


class NameTaken(Exception):
    pass


class TooManyCharacters(Exception):
    pass


@dataclass(frozen=True)
class SavedCharacter:
    id: str
    profile: Profile
    quest: Quest = Quest()
    xp: int = 0


class Storage:
    """Whoever signs in gets a secret key, so the password is not needed every time.

    Only the hashes of keys and passwords are saved, so the file does not let anyone in.
    """

    def __init__(self, path: str = IN_MEMORY) -> None:
        if path != IN_MEMORY:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._database = sqlite3.connect(path, check_same_thread=False)
        with self._database:
            self._database.execute(
                "CREATE TABLE IF NOT EXISTS characters ("
                " number INTEGER PRIMARY KEY,"  # grows by itself, so it keeps the order
                " id TEXT NOT NULL UNIQUE,"
                " owner TEXT NOT NULL,"
                " name TEXT NOT NULL UNIQUE,"  # in small letters: Jonas and JONAS are the same
                " profile TEXT NOT NULL,"
                " quest TEXT NOT NULL DEFAULT '{}',"
                " xp INTEGER NOT NULL DEFAULT 0)"
            )
            # Files made before there were quests or levels do not have these columns yet.
            columns = [row[1] for row in self._database.execute("PRAGMA table_info(characters)")]
            if "quest" not in columns:
                self._database.execute(
                    "ALTER TABLE characters ADD COLUMN quest TEXT NOT NULL DEFAULT '{}'"
                )
            if "xp" not in columns:
                self._add_levels()
            self._database.execute(
                "CREATE TABLE IF NOT EXISTS accounts ("
                " id TEXT PRIMARY KEY,"  # the owner of characters
                " name TEXT NOT NULL UNIQUE,"  # in small letters
                " password TEXT NOT NULL)"  # see server/passwords.py
            )
            self._database.execute(
                "CREATE TABLE IF NOT EXISTS keys (key TEXT PRIMARY KEY, account TEXT NOT NULL)"
            )

    def _add_levels(self) -> None:
        """Nobody loses the work that was done before there were levels."""
        self._database.execute("ALTER TABLE characters ADD COLUMN xp INTEGER NOT NULL DEFAULT 0")
        for row_id, quest in self._database.execute("SELECT id, quest FROM characters").fetchall():
            self._database.execute(
                "UPDATE characters SET xp = ? WHERE id = ?", (_xp_earned_by(_read_quest(quest)), row_id)
            )

    # --- Accounts ---

    def add_account(self, name: str, password: str, old_key: str | None = None) -> str:
        """Returns its id. password is already hashed. The characters of the old key move to the account."""
        account = str(uuid.uuid4())
        try:
            with self._database:
                self._database.execute(
                    "INSERT INTO accounts (id, name, password) VALUES (?, ?, ?)", (account, name.casefold(), password)
                )
                if old_key:
                    self._database.execute(
                        "UPDATE characters SET owner = ? WHERE owner = ?", (account, _hash(old_key))
                    )
        except sqlite3.IntegrityError:
            raise NameTaken from None
        return account

    def find_account(self, name: str) -> tuple[str, str] | None:
        """Its id and hashed password."""
        return self._database.execute(
            "SELECT id, password FROM accounts WHERE name = ?", (name.casefold(),)
        ).fetchone()

    def set_password(self, name: str, password: str) -> None:
        """The old keys stop working: a stranger may have one of them."""
        account, _ = self.find_account(name)
        with self._database:
            self._database.execute("UPDATE accounts SET password = ? WHERE id = ?", (password, account))
            self._database.execute("DELETE FROM keys WHERE account = ?", (account,))

    def make_key(self, account: str) -> str:
        key = secrets.token_urlsafe(32)
        with self._database:
            self._database.execute("INSERT INTO keys (key, account) VALUES (?, ?)", (_hash(key), account))
            self._database.execute(  # the oldest ones are forgotten
                "DELETE FROM keys WHERE account = ? AND rowid NOT IN"
                " (SELECT rowid FROM keys WHERE account = ? ORDER BY rowid DESC LIMIT ?)",
                (account, account, MOST_KEYS),
            )
        return key

    def account_of(self, key: str) -> str | None:
        row = self._database.execute("SELECT account FROM keys WHERE key = ?", (_hash(key),)).fetchone()
        return row[0] if row else None

    def delete_key(self, key: str) -> None:
        with self._database:
            self._database.execute("DELETE FROM keys WHERE key = ?", (_hash(key),))

    # --- Characters ---

    def characters_of_old_key(self, key: str) -> list[SavedCharacter]:
        """Before there were accounts, the hash of a key was the owner."""
        return self.characters_of(_hash(key))

    def characters_of(self, account: str) -> list[SavedCharacter]:
        rows = self._database.execute(
            "SELECT id, profile, quest, xp FROM characters WHERE owner = ? ORDER BY number",
            (account,),
        )
        return [
            SavedCharacter(row_id, _read_profile(profile), _read_quest(quest), xp)
            for row_id, profile, quest, xp in rows
        ]

    def create(self, account: str, profile: Profile) -> SavedCharacter:
        if len(self.characters_of(account)) >= MAX_CHARACTERS:
            raise TooManyCharacters
        character = SavedCharacter(str(uuid.uuid4()), profile)
        try:
            with self._database:
                self._database.execute(
                    "INSERT INTO characters (id, owner, name, profile) VALUES (?, ?, ?, ?)",
                    (character.id, account, profile.name.casefold(), json.dumps(asdict(profile))),
                )
        except sqlite3.IntegrityError:
            raise NameTaken from None
        return character

    def save_progress(self, character_id: str, quest: Quest, xp: int) -> None:
        with self._database:
            self._database.execute(
                "UPDATE characters SET quest = ?, xp = ? WHERE id = ?",
                (json.dumps(asdict(quest)), xp, character_id),
            )

    def delete(self, account: str, character_id: str) -> None:
        with self._database:
            self._database.execute(
                "DELETE FROM characters WHERE id = ? AND owner = ?", (character_id, account)
            )


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _xp_earned_by(quest: Quest) -> int:
    """What the finished work of someone from the time without levels is worth."""
    vegetables = sum(quest.picked) if quest.stage in ("new", "picking") else len(quest.picked)
    return vegetables * VEGETABLE_XP + quest.piles_gathered * PILE_XP + quest.has_won * CYCLOPS_XP


def _read_profile(text: str) -> Profile:
    try:
        return _profile_parser.validate_json(text)
    except ValidationError:
        # For example, a color that the game no longer has. Better plain looks than a lost character.
        logger.warning("Could not read all of a saved character: %s", text)
        return Profile(json.loads(text)["name"])


def _read_quest(text: str) -> Quest:
    try:
        quest = _quest_parser.validate_json(text)
    except ValidationError:
        logger.warning("Could not read a saved task: %s", text)
        return Quest()
    new = Quest()
    if len(quest.strokes) != len(new.strokes):  # the game now has more or fewer piles
        quest = replace(quest, strokes=new.strokes)
    if len(quest.picked) != len(new.picked):
        quest = replace(quest, picked=new.picked)
    if len(quest.feathers) != len(new.feathers):
        quest = replace(quest, feathers=new.feathers)
    return quest

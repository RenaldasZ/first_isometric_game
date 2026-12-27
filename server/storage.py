"""Remembers everyone's characters, also after the server is turned off. They are kept in one file."""
import hashlib
import json
import logging
import sqlite3
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from shared.profile import MAX_CHARACTERS, Profile
from shared.quests import Quest

logger = logging.getLogger(__name__)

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


class Storage:
    """An owner is recognized by a secret key. Only its hash is saved, so the file reveals no keys."""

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
                " quest TEXT NOT NULL DEFAULT '{}')"
            )
            # Files made before there were quests do not have this column yet.
            columns = [row[1] for row in self._database.execute("PRAGMA table_info(characters)")]
            if "quest" not in columns:
                self._database.execute(
                    "ALTER TABLE characters ADD COLUMN quest TEXT NOT NULL DEFAULT '{}'"
                )

    def characters_of(self, key: str) -> list[SavedCharacter]:
        rows = self._database.execute(
            "SELECT id, profile, quest FROM characters WHERE owner = ? ORDER BY number",
            (_hash(key),),
        )
        return [
            SavedCharacter(row_id, _read_profile(profile), _read_quest(quest))
            for row_id, profile, quest in rows
        ]

    def create(self, key: str, profile: Profile) -> SavedCharacter:
        if len(self.characters_of(key)) >= MAX_CHARACTERS:
            raise TooManyCharacters
        character = SavedCharacter(str(uuid.uuid4()), profile)
        try:
            with self._database:
                self._database.execute(
                    "INSERT INTO characters (id, owner, name, profile) VALUES (?, ?, ?, ?)",
                    (character.id, _hash(key), profile.name.casefold(), json.dumps(asdict(profile))),
                )
        except sqlite3.IntegrityError:
            raise NameTaken from None
        return character

    def save_quest(self, character_id: str, quest: Quest) -> None:
        with self._database:
            self._database.execute(
                "UPDATE characters SET quest = ? WHERE id = ?",
                (json.dumps(asdict(quest)), character_id),
            )

    def delete(self, key: str, character_id: str) -> None:
        with self._database:
            self._database.execute(
                "DELETE FROM characters WHERE id = ? AND owner = ?", (character_id, _hash(key))
            )


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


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
    return quest

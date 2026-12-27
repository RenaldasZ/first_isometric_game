"""Who a player is: the name, the looks and the thing found in the basket. Chosen once, before the game."""
from dataclasses import dataclass
from typing import Literal

Gender = Literal["male", "female"]
HairStyle = Literal["short", "long"]
HairColor = Literal["brown", "black", "blond", "red"]
Skin = Literal["fair", "tanned", "brown", "dark"]
Cloth = Literal["wool", "blue", "green", "red", "ochre"]
Keepsake = Literal["shell", "anchor", "feather"]  # what each one does: shared/units.py

NAME_LENGTH = (2, 16)  # shortest and longest
MAX_CHARACTERS = 3  # for one person


@dataclass(frozen=True)
class Profile:
    name: str
    gender: Gender = "male"  # changes only the looks; characters made before this choice are male
    hair_style: HairStyle = "short"
    hair_color: HairColor = "brown"
    skin: Skin = "tanned"
    cloth: Cloth = "wool"
    keepsake: Keepsake = "shell"


def is_name_character(character: str) -> bool:
    return character.isalnum() or character in " -'"


def is_good_name(name: str) -> bool:
    shortest, longest = NAME_LENGTH
    return (
        shortest <= len(name) <= longest
        and name[0].isalpha()
        and name == " ".join(name.split())  # no extra spaces
        and all(is_name_character(character) for character in name)
    )

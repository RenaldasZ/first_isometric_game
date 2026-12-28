"""The rules for passwords. Both sides check them. An account's name follows the rules of a character's name."""

PASSWORD_LENGTH = (8, 64)  # shortest and longest
FEWEST_DIFFERENT = 4  # characters; "aaaaaaaa" is too easy
EASY = (  # what everyone tries first
    "12345678", "87654321", "password", "qwertyui", "asdfghjk", "iloveyou", "slaptazod", "slaptažod", "abcdefgh",
)


def is_good_password(password: str) -> bool:
    shortest, longest = PASSWORD_LENGTH
    return shortest <= len(password) <= longest and password.isprintable()


def is_easy_password(password: str, name: str) -> bool:
    """Someone who knows the name of the account would guess it soon."""
    small = password.casefold()
    without_numbers = small.strip("0123456789")
    return (
        len(set(small)) < FEWEST_DIFFERENT
        or without_numbers == name.casefold()
        or small.startswith(EASY)
    )

"""Passwords are never saved. Only what is made from them is, and nobody can turn that back into a password."""
import hashlib
import hmac
import secrets
import unicodedata

# How much work one check is. It makes guessing slow for someone who has stolen the file with accounts.
COST, BLOCK, PASSES = 2**15, 8, 3
MOST_MEMORY = 128 * 2**20  # bytes; one check needs 32 million


def hash_password(password: str) -> str:
    """The costs are saved too, so old passwords still work when the numbers above change."""
    salt = secrets.token_bytes(16)  # two people with the same password get different results
    return f"{COST}${BLOCK}${PASSES}${salt.hex()}${_digest(password, salt, COST, BLOCK, PASSES).hex()}"


def is_right_password(password: str, saved: str | None) -> bool:
    """saved is None when there is no such account. That takes as long, so the time tells nothing."""
    if saved is None:
        hash_password(password)
        return False
    cost, block, passes, salt, digest = saved.split("$")
    made = _digest(password, bytes.fromhex(salt), int(cost), int(block), int(passes))
    return hmac.compare_digest(made, bytes.fromhex(digest))


def _digest(password: str, salt: bytes, cost: int, block: int, passes: int) -> bytes:
    # The same letter, for example "ą", can be written in two ways inside a computer.
    text = unicodedata.normalize("NFKC", password).encode()
    return hashlib.scrypt(text, salt=salt, n=cost, r=block, p=passes, maxmem=MOST_MEMORY)

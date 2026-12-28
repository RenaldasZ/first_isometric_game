"""For the owner of the server: gives a new password to someone who has forgotten theirs.

Run from the project root: python -m server.set_password NAME
"""
import argparse
import getpass

from server.config import settings
from server.passwords import hash_password
from server.storage import Storage
from shared.account import PASSWORD_LENGTH, is_easy_password, is_good_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Set a new password for an account")
    parser.add_argument("name", help="the name of the account")
    name = parser.parse_args().name
    storage = Storage(settings.DATABASE)
    if not storage.find_account(name):
        raise SystemExit(f"There is no account called {name}.")
    password = getpass.getpass("New password (it is not shown while you type): ")
    if not is_good_password(password):
        raise SystemExit("A password has from {} to {} characters.".format(*PASSWORD_LENGTH))
    if is_easy_password(password, name):
        raise SystemExit("This password is too easy to guess.")
    storage.set_password(name, hash_password(password))
    print("Done. Everyone who used this account has to sign in again.")


if __name__ == "__main__":
    main()

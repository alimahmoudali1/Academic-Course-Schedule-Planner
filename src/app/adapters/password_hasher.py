"""PasswordHasher: an Adapter around the bcrypt library (bonus 1D, NFR-03).

The app talks to this small interface only:
    hash(raw)            -> the hash to store
    verify(raw, hashed)  -> True if the password matches the stored hash

This is the only module that imports bcrypt. To change the algorithm (e.g. argon2)
or how many rounds are used, change this file; User and the rest of the app stay as
they are. Tests can also pass a fake hasher instead of the real, slow one.
"""
import bcrypt
from flask import current_app, has_app_context

DEFAULT_ROUNDS = 12  # bcrypt cost factor; the testing config lowers it to 4


class PasswordHasher:
    """Hashes and checks passwords with bcrypt."""

    MAX_BYTES = 72  # bcrypt uses at most 72 bytes of the UTF-8 password; hash() refuses more

    def __init__(self, rounds=DEFAULT_ROUNDS):
        self.rounds = rounds

    def hash(self, raw):
        """A new salted bcrypt hash of `raw`, as text to store in the database."""
        return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt(self.rounds)).decode("utf-8")

    def verify(self, raw, hashed):
        """True only if `raw` matches `hashed`; an empty or unusable value is just False."""
        if not raw or not hashed:
            return False
        try:
            return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))
        except ValueError:  # e.g. a password longer than bcrypt's 72-byte limit, or a bad hash
            return False


def get_password_hasher():
    """The app's hasher: rounds from the BCRYPT_ROUNDS setting, or the default outside an app."""
    rounds = current_app.config.get("BCRYPT_ROUNDS", DEFAULT_ROUNDS) if has_app_context() else DEFAULT_ROUNDS
    return PasswordHasher(rounds)

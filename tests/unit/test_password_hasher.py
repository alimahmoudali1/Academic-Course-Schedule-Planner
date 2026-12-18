"""Bonus 1D: the PasswordHasher adapter around bcrypt (NFR-03)."""
from src.app.adapters import password_hasher as hasher_module
from src.app.adapters.password_hasher import DEFAULT_ROUNDS, PasswordHasher, get_password_hasher
from src.app.models import Student

FAST = PasswordHasher(rounds=4)  # the lowest bcrypt cost, so the tests stay fast


def test_hash_is_a_salted_bcrypt_string_not_the_password():
    first = FAST.hash("Secret@123")
    second = FAST.hash("Secret@123")
    assert first != "Secret@123" and first.startswith("$2")
    assert first != second  # a new salt every time
    assert "$04$" in first  # the rounds we asked for


def test_verify_accepts_only_the_right_password():
    hashed = FAST.hash("Secret@123")
    assert FAST.verify("Secret@123", hashed)
    assert not FAST.verify("secret@123", hashed)


def test_verify_is_false_for_empty_or_unusable_values():
    hashed = FAST.hash("Secret@123")
    assert not FAST.verify("", hashed)
    assert not FAST.verify(None, hashed)
    assert not FAST.verify("Secret@123", "")
    assert not FAST.verify("Secret@123", "not-a-bcrypt-hash")
    assert not FAST.verify("x" * 100, hashed)  # longer than bcrypt's 72-byte limit


def test_rounds_come_from_the_app_config(app):
    assert get_password_hasher().rounds == app.config["BCRYPT_ROUNDS"] == 4  # testing config


def test_default_rounds_outside_an_app():
    assert get_password_hasher().rounds == DEFAULT_ROUNDS == 12


class FakeHasher:
    """Stands in for bcrypt: shows that User only talks to the adapter's interface."""

    def hash(self, raw):
        return f"fake:{raw}"

    def verify(self, raw, hashed):
        return hashed == f"fake:{raw}"


def test_user_hashes_and_checks_through_the_adapter(monkeypatch):
    monkeypatch.setattr("src.app.models.user.get_password_hasher", FakeHasher)
    user = Student(university_id="1", full_name="A", email="a@x.edu")
    user.set_password("Secret@123")
    assert user.password_hash == "fake:Secret@123"
    assert user.check_password("Secret@123") and not user.check_password("wrong")


def test_only_the_adapter_imports_bcrypt():
    import pathlib

    app_dir = pathlib.Path(hasher_module.__file__).parents[1]
    users = [p.relative_to(app_dir).as_posix() for p in app_dir.rglob("*.py")
             if "import bcrypt" in p.read_text(encoding="utf-8")]
    assert users == ["adapters/password_hasher.py"]

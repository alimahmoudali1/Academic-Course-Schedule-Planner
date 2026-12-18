"""FR-21 Change password: the rules in User.change_password (bonus 2)."""
import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import User
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL, STUDENT_PASSWORD

NEW = "NewPass@2026"


@pytest.fixture
def student(app):
    return UserRepository.find_by_email(STUDENT_EMAIL)


def stored(user_id):
    """The user as stored in the database (not the in-memory copy)."""
    db.session.expire_all()
    return db.session.get(User, user_id)


def test_change_password_saves_a_new_hash(student):
    old_hash = student.password_hash
    result = student.change_password(STUDENT_PASSWORD, NEW, NEW)
    assert result.ok and result.errors == []
    user = stored(student.id)
    assert user.password_hash != old_hash and NEW not in user.password_hash
    assert user.check_password(NEW) and not user.check_password(STUDENT_PASSWORD)


def test_wrong_current_password_is_reported_alone(student):
    result = student.change_password("wrong", "", "different")
    assert not result.ok
    assert result.errors == ["Current password is incorrect."]
    assert stored(student.id).check_password(STUDENT_PASSWORD)


@pytest.mark.parametrize("new, confirm, errors", [
    ("", "", ["Please enter a new password."]),
    (NEW, "Other@2026", ["New passwords do not match."]),
    (STUDENT_PASSWORD, STUDENT_PASSWORD, ["New password must be different from the current one."]),
    ("x" * 73, "x" * 73, ["New password must be 72 bytes or fewer."]),
    ("é" * 37, "é" * 37, ["New password must be 72 bytes or fewer."]),  # 37 letters = 74 bytes in UTF-8
    ("", "Other@2026", ["Please enter a new password.", "New passwords do not match."]),
])
def test_refused_change_lists_every_reason_and_keeps_the_password(student, new, confirm, errors):
    result = student.change_password(STUDENT_PASSWORD, new, confirm)
    assert not result.ok and result.errors == errors
    assert stored(student.id).check_password(STUDENT_PASSWORD)


def test_exactly_72_bytes_is_allowed(student):
    assert student.change_password(STUDENT_PASSWORD, "x" * 72, "x" * 72).ok
    assert stored(student.id).check_password("x" * 72)


def test_save_failure_keeps_the_old_password(student, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = student.change_password(STUDENT_PASSWORD, NEW, NEW)
    monkeypatch.undo()

    assert not result.ok
    assert result.errors == ["Save failed. Your password was not changed."]
    assert stored(student.id).check_password(STUDENT_PASSWORD)


def test_new_password_is_hashed_through_the_adapter(student, monkeypatch):
    class FakeHasher:
        def hash(self, raw):
            return f"fake:{raw}"

        def verify(self, raw, hashed):
            return hashed == f"fake:{raw}" or hashed.startswith("$2")  # the seeded bcrypt hash

    monkeypatch.setattr("src.app.models.user.get_password_hasher", FakeHasher)
    assert student.change_password(STUDENT_PASSWORD, NEW, NEW).ok
    assert stored(student.id).password_hash == f"fake:{NEW}"

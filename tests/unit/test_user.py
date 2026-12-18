"""Unit tests for the User model (NFR-03: bcrypt hashes only)."""
from src.app.models import Administrator, Student, User
from src.app.repositories import UserRepository


def test_password_is_hashed(app):
    user = Student(university_id="1", full_name="A", email="a@x.edu")
    user.set_password("Secret@123")
    assert user.password_hash != "Secret@123"
    assert user.password_hash.startswith("$2")


def test_check_password_accepts_only_the_right_one(app):
    user = Student(university_id="1", full_name="A", email="a@x.edu")
    user.set_password("Secret@123")
    assert user.check_password("Secret@123")
    assert not user.check_password("secret@123")
    assert not user.check_password("")
    assert not user.check_password("x" * 100)  # longer than bcrypt's limit


def test_seeded_users_have_roles_and_no_plaintext(app):
    student = UserRepository.find_by_email("STUDENT@zewailcity.edu.eg")  # case-insensitive
    admin = UserRepository.find_by_email("admin@zewailcity.edu.eg")
    assert isinstance(student, Student) and not student.is_admin()
    assert isinstance(admin, Administrator) and admin.is_admin()
    for user in User.query.all():
        assert user.password_hash.startswith("$2")
    assert UserRepository.find_by_email("nobody@zewailcity.edu.eg") is None

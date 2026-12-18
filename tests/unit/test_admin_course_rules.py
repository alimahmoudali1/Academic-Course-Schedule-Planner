"""FR-16 Manage course catalog: Course rules, on an in-memory database with the seeded catalog."""
import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, CompletedCourseRecord, Course, course_prerequisites
from src.app.models.course import SAVE_FAILED
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL

FORMAT_ERROR = "must be 2 to 5 capital letters, a space and 3 digits"
CREDITS_ERROR = "Credits must be a whole number from 1 to 6."


def make(code="TEST 101", title="Testing", department="CSAI", credits="3"):
    return Course.create(code, title, department, credits, "A course made in a test.")


# ----- create -----------------------------------------------------------------------

def test_create_course(app):
    result = make(code="test101", department="csai")
    assert result.ok and result.errors == []
    course = Course.find_by_code("TEST 101")
    assert (course.code, course.title, course.department, course.credits) == (
        "TEST 101", "Testing", "CSAI", 3)


@pytest.mark.parametrize("typed", ["csai203", " Csai  203 ", "CSAI 203"])
def test_course_code_is_normalised(typed):
    assert Course.normalize_code(typed) == "CSAI 203"


@pytest.mark.parametrize("bad_code", ["C 203", "CSAIXX 203", "CSAI 2030", "CSAI 20", "203 CSAI"])
def test_invalid_code_is_refused(app, bad_code):
    result = make(code=bad_code)
    assert not result.ok
    assert FORMAT_ERROR in result.errors[0]


def test_duplicate_code_is_refused(app):
    result = make(code="csai203")
    assert result.errors == ["Course CSAI 203 already exists."]


@pytest.mark.parametrize("credits", ["0", "7", "2.5", "abc", "", "-1"])
def test_credits_must_be_1_to_6(app, credits):
    assert make(credits=credits).errors == [CREDITS_ERROR]


@pytest.mark.parametrize("credits", ["1", "6"])
def test_credit_limits_are_allowed(app, credits):
    assert make(credits=credits).ok


def test_every_reason_is_reported(app):
    result = Course.create("", "  ", "", "9")
    assert result.errors == [
        "Course code is required.",
        "Title is required.",
        "Department is required.",
        CREDITS_ERROR,
    ]


# ----- update -----------------------------------------------------------------------

def test_update_changes_fields_but_never_the_code(app):
    make()
    course = Course.find_by_code("TEST 101")
    assert course.update("Testing 2", "math", "4", "New text").ok
    db.session.expire_all()
    assert (course.code, course.title, course.department, course.credits, course.description) == (
        "TEST 101", "Testing 2", "MATH", 4, "New text")


def test_refused_update_keeps_old_values(app):
    make()
    course = Course.find_by_code("TEST 101")
    result = course.update("", "CSAI", "9")
    assert result.errors == ["Title is required.", CREDITS_ERROR]
    db.session.expire_all()
    assert (course.title, course.credits) == ("Testing", 3)


# ----- delete -----------------------------------------------------------------------

def test_delete_unused_course_also_removes_its_prerequisite_rules(app):
    make()
    course = Course.find_by_code("TEST 101")
    course.prerequisites.append(Course.find_by_code("ENGL 156"))
    db.session.commit()
    course_id = course.id

    assert course.delete().ok
    assert Course.find_by_code("TEST 101") is None
    rules = db.session.query(course_prerequisites).filter_by(course_id=course_id).count()
    assert rules == 0
    assert Course.find_by_code("ENGL 156") is not None  # the prerequisite itself stays


def test_delete_blocked_by_sections_and_prerequisite_rules(app):
    engl = Course.find_by_code("ENGL 156")  # 2 seeded sections; ENGL 157 requires it
    result = engl.delete()
    assert not result.ok
    assert result.errors[0] == "ENGL 156 can't be deleted while it is in use."
    assert "ENGL 156 has 2 sections." in result.errors
    assert any(e.startswith("ENGL 156 is a prerequisite of") and "ENGL 157" in e
               for e in result.errors)
    assert Course.find_by_code("ENGL 156") is not None


def test_delete_blocked_by_completed_records(app):
    make()
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    assert CompletedCourseRecord.create(student.id, "TEST 101", fall.id, "A").ok
    result = Course.find_by_code("TEST 101").delete()
    assert result.errors == [
        "TEST 101 can't be deleted while it is in use.",
        "TEST 101 is in 1 completed-course record.",
    ]


def test_save_failure_saves_nothing(app, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    assert make().errors == [SAVE_FAILED]
    monkeypatch.undo()
    assert Course.find_by_code("TEST 101") is None

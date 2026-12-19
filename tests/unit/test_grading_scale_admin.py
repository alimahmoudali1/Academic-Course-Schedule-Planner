"""Bonus FR-23 Manage the grading scale: GradeScale rules on the seeded scale (A ... F, P)."""
from decimal import Decimal

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, CompletedCourseRecord, Course, GradeScale
from src.app.models.grade_scale import GRADE_IN_USE, LABEL_EXISTS, POINTS_RANGE, SAVE_FAILED
from src.app.repositories import GradeRepository, RecordRepository, UserRepository
from tests.conftest import STUDENT_EMAIL


def grade(label):
    db.session.expire_all()
    return GradeRepository.find(label)


def give_record(label):
    """The demo student completed ENGL 156 in Fall 2026 with this grade."""
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    db.session.add(CompletedCourseRecord(
        student_id=student.id, course_id=Course.find_by_code("ENGL 156").id,
        term_id=AcademicTerm.query.filter_by(name="Fall 2026").one().id, grade=GradeRepository.find(label)))
    db.session.commit()


# ----- delete ---------------------------------------------------------------------

def test_grade_used_by_records_cannot_be_removed(app):
    """T16: a label used by a record, and F, can't be deleted; the scale is unchanged."""
    give_record("B+")
    assert grade("B+").delete().errors == [GRADE_IN_USE]
    assert grade("F").delete().errors == ["F can't be removed: prerequisites use it as the failing grade."]
    assert grade("B+") is not None and grade("F") is not None
    assert len(GradeRepository.all()) == 12


def test_unused_grade_can_be_removed(app):
    assert grade("D+").delete().ok
    assert grade("D+") is None


def test_uses_grade(app):
    assert not RecordRepository.uses_grade("A")
    give_record("A")
    assert RecordRepository.uses_grade("A")


# ----- create ---------------------------------------------------------------------

def test_add_a_grade(app):
    result = GradeScale.create(" a+ ", "4.00", False)
    assert result.ok
    added = grade("A+")
    assert added.grade_points == Decimal("4.00") and added.is_pass_fail is False


def test_duplicate_label_is_refused(app):
    assert GradeScale.create("b+", "3.30").errors == [LABEL_EXISTS]


@pytest.mark.parametrize("points", ["4.01", "-0.5", "9"])
def test_points_out_of_range_are_refused(app, points):
    assert GradeScale.create("X", points).errors == [POINTS_RANGE]


@pytest.mark.parametrize("points, error", [
    ("abc", "Points must be a number, for example 3.30."),
    ("3.333", "Points can have at most 2 decimals."),
    ("", "Points must be a number, for example 3.30."),
])
def test_bad_points_are_refused(app, points, error):
    assert GradeScale.create("X", points).errors == [error]


@pytest.mark.parametrize("label, error", [
    ("", "Grade label is required."),
    ("ABCDEF", "Grade label must be 1 to 5 letters, digits, + or -."),
    ("A*", "Grade label must be 1 to 5 letters, digits, + or -."),
])
def test_bad_labels_are_refused(app, label, error):
    assert GradeScale.create(label, "1.00").errors == [error]


# ----- update ---------------------------------------------------------------------

def test_points_of_a_used_grade_can_change(app):
    give_record("B")
    assert grade("B").update("B", "3.10", False).ok
    assert grade("B").grade_points == Decimal("3.10")


def test_used_grade_and_f_keep_their_label(app):
    give_record("C")
    assert grade("C").update("C0", "2.00").errors == [
        "This grade is used by completed records and can't be renamed."]
    assert grade("F").update("E", "0.00").errors == [
        "F can't be renamed: prerequisites use it as the failing grade."]


def test_unused_grade_can_be_renamed(app):
    assert grade("D").update("D0", "1.00").ok
    assert grade("D0") is not None and grade("D") is None


def test_rename_to_an_existing_label_is_refused(app):
    assert grade("D").update("A", "1.00").errors == [LABEL_EXISTS]


def test_save_failure_keeps_the_old_scale(app, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = grade("A-").update("A-", "3.75", False)
    monkeypatch.undo()
    assert result.errors == [SAVE_FAILED]
    assert grade("A-").grade_points == Decimal("3.70")

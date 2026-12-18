"""FR-13 CompletedCourseRecord rules, on an in-memory database."""
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, Student
from src.app.models.completed_course_record import (
    SAVE_FAILED,
    CompletedCourseRecord,
    normalize_course_code,
)
from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.models.results import MISSING, SATISFIED, UNDETERMINED
from src.app.repositories import GradeRepository, RecordRepository
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL

Record = CompletedCourseRecord


@pytest.fixture
def ctx(app):
    """Seeded data plus a past term, a future term and the demo student."""
    GradeRepository.seed()
    today = date.today()
    past = AcademicTerm(name="Past Term", start_date=today - timedelta(days=400),
                        end_date=today - timedelta(days=300))
    future = AcademicTerm(name="Future Term", start_date=today + timedelta(days=300),
                          end_date=today + timedelta(days=400))
    db.session.add_all([past, future])
    db.session.commit()
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    return {"student": student, "past": past, "future": future}


def records_of(student):
    return RecordRepository.list_for_student(student.id)


# ----- create: valid cases ------------------------------------------------------

def test_create_valid_record(ctx):
    result = Record.create(ctx["student"].id, "ENGL 156", ctx["past"].id, "B+")
    assert result.ok and result.errors == []
    [record] = records_of(ctx["student"])
    assert (record.course.code, record.term.name, record.grade.grade_label) == (
        "ENGL 156", "Past Term", "B+")


def test_create_without_grade_is_allowed(ctx):
    assert Record.create(ctx["student"].id, "ENGL 156", ctx["past"].id, "").ok
    [record] = records_of(ctx["student"])
    assert record.grade is None
    assert record.counts_as_completed()


@pytest.mark.parametrize("typed", ["engl156", " Engl  156 ", "ENGL 156"])
def test_course_code_is_normalised(typed):
    assert normalize_course_code(typed) == "ENGL 156"


def test_same_course_in_another_term_is_allowed(ctx):
    student = ctx["student"]
    assert Record.create(student.id, "ENGL 156", ctx["past"].id, "F").ok
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()  # started before today
    assert Record.create(student.id, "ENGL 156", fall.id, "C").ok
    assert len(records_of(student)) == 2


# ----- create: refused cases (SRS UC-11 alternatives) ---------------------------

def test_duplicate_course_and_term_is_refused(ctx):
    student, past = ctx["student"], ctx["past"]
    assert Record.create(student.id, "ENGL 156", past.id, "A").ok
    result = Record.create(student.id, "engl156", past.id, "B")
    assert not result.ok
    assert result.errors == ["You already have a record for ENGL 156 in Past Term."]
    assert len(records_of(student)) == 1


def test_unknown_grade_is_refused(ctx):
    result = Record.create(ctx["student"].id, "ENGL 156", ctx["past"].id, "A+")
    assert result.errors == ["Grade 'A+' is not on the grading scale."]
    assert records_of(ctx["student"]) == []


def test_term_not_started_is_refused(ctx):
    result = Record.create(ctx["student"].id, "ENGL 156", ctx["future"].id, "A")
    assert result.errors == ["Future Term has not started yet, so it can't have a completed course."]


def test_every_reason_is_reported(ctx):
    result = Record.create(ctx["student"].id, "XYZ 999", 99999, "Z")
    assert not result.ok
    assert result.errors == [
        "Course XYZ 999 was not found in the catalog.",
        "The selected term does not exist.",
        "Grade 'Z' is not on the grading scale.",
    ]


def test_missing_course_and_term_are_refused(ctx):
    result = Record.create(ctx["student"].id, "  ", None)
    assert result.errors == ["Please enter a course code.", "Please choose a term."]


# ----- F, update, delete ----------------------------------------------------------

def test_f_is_stored_but_does_not_count(ctx):
    assert Record.create(ctx["student"].id, "ENGL 156", ctx["past"].id, "f").ok
    [record] = records_of(ctx["student"])
    assert record.grade.grade_label == "F"
    assert not record.counts_as_completed()


def test_update_changes_term_and_grade(ctx):
    student = ctx["student"]
    Record.create(student.id, "ENGL 156", ctx["past"].id, "C")
    [record] = records_of(student)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    assert record.update(fall.id, "A-").ok
    assert (record.term.name, record.grade.grade_label) == ("Fall 2026", "A-")
    assert record.update(fall.id, "").ok  # clearing the grade is allowed
    assert record.grade is None


def test_update_refused_keeps_old_values(ctx):
    student, past = ctx["student"], ctx["past"]
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    Record.create(student.id, "ENGL 156", past.id, "C")
    Record.create(student.id, "ENGL 156", fall.id, "B")
    old = next(r for r in records_of(student) if r.term_id == past.id)
    result = old.update(fall.id, "Z")
    assert result.errors == [
        "Grade 'Z' is not on the grading scale.",
        "You already have a record for ENGL 156 in Fall 2026.",
    ]
    db.session.expire_all()
    assert (old.term_id, old.grade.grade_label) == (past.id, "C")


def test_delete_removes_only_that_record(ctx):
    student = ctx["student"]
    Record.create(student.id, "ENGL 156", ctx["past"].id, "A")
    Record.create(student.id, "ENGL 157", ctx["past"].id, "B")
    first = next(r for r in records_of(student) if r.course.code == "ENGL 156")
    assert first.delete().ok
    assert [r.course.code for r in records_of(student)] == ["ENGL 157"]


def test_save_failure_rolls_back_and_keeps_records(ctx, monkeypatch):
    student = ctx["student"]
    Record.create(student.id, "ENGL 156", ctx["past"].id, "A")

    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = Record.create(student.id, "ENGL 157", ctx["past"].id, "B")
    assert result.errors == [SAVE_FAILED]
    monkeypatch.undo()
    assert [r.course.code for r in records_of(student)] == ["ENGL 156"]


# ----- queries --------------------------------------------------------------------

def test_list_for_student_only_own_records_newest_term_first(ctx):
    student, past = ctx["student"], ctx["past"]
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    other = Student(university_id="202499999", full_name="Other Student",
                    email="other@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add(other)
    db.session.commit()
    Record.create(student.id, "ENGL 157", past.id, "A")
    Record.create(student.id, "ENGL 156", past.id, "A")
    Record.create(student.id, "ENGL 156", fall.id, "B")
    Record.create(other.id, "ENGL 156", past.id, "A")
    listed = [(r.term.name, r.course.code) for r in RecordRepository.list_for_student(student.id)]
    assert listed == [("Fall 2026", "ENGL 156"), ("Past Term", "ENGL 156"), ("Past Term", "ENGL 157")]
    assert len(RecordRepository.list_for_student(other.id)) == 1


def test_find_for_student_hides_other_students_records(ctx):
    student = ctx["student"]
    Record.create(student.id, "ENGL 156", ctx["past"].id, "A")
    [record] = records_of(student)
    assert RecordRepository.find_for_student(record.id, student.id) is record
    assert RecordRepository.find_for_student(record.id, student.id + 1000) is None
    assert RecordRepository.find_for_student(99999, student.id) is None


def test_exists(ctx):
    student, past = ctx["student"], ctx["past"]
    course = Course.query.filter_by(code="ENGL 156").one()
    assert not RecordRepository.exists(student.id, course.id, past.id)
    Record.create(student.id, "ENGL 156", past.id)
    assert RecordRepository.exists(student.id, course.id, past.id)


def test_real_records_feed_the_prerequisite_checker(ctx):
    """FR-06 with real FR-13 records: ENGL 157 needs ENGL 156."""
    student, past = ctx["student"], ctx["past"]
    engl157 = Course.query.filter_by(code="ENGL 157").one()
    assert [p.code for p in engl157.prerequisites] == ["ENGL 156"]
    assert PrerequisiteChecker.check(engl157, records_of(student)).status == UNDETERMINED
    Record.create(student.id, "ENGL 156", past.id, "F")
    assert PrerequisiteChecker.check(engl157, records_of(student)).status == MISSING
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    Record.create(student.id, "ENGL 156", fall.id, "B")
    assert PrerequisiteChecker.check(engl157, records_of(student)).status == SATISFIED

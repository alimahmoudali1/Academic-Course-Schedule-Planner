"""FR-17 Manage sections and FR-18 Section capacities: CourseSection / ScheduleSession rules."""
from datetime import time

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, ScheduleSession
from src.app.models.course_section import SAVE_FAILED
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL

CAPACITY_ERROR = "Capacity must be a whole number of 0 or more."


def row(type="Lecture", day="Sun", start="14:00", end="16:00", room="R 9"):
    return {"type": type, "day": day, "start": start, "end": end, "room": room}


BLANK = {"type": "Lecture", "day": "", "start": "", "end": "", "room": ""}


@pytest.fixture
def ctx(app):
    return {
        "fall": AcademicTerm.query.filter_by(name="Fall 2026").one(),
        "engl": Course.query.filter_by(code="ENGL 156").one(),
        "sch": Course.query.filter_by(code="SCH 210").one(),
    }


def seeded(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


def section_count():
    return CourseSection.query.count()


# ----- FR-17 create -------------------------------------------------------------------

def test_create_section_with_its_sessions(ctx):
    rows = [row(), row(type="Lab", day="Tue", start="13:00", end="15:00", room="Lab 1"), BLANK]
    result = CourseSection.create(ctx["sch"].id, ctx["fall"].id, "05", "Dr. Test", "30", rows)
    assert result.ok and result.errors == []
    section = seeded("SCH 210", "05")
    assert (section.label, section.instructor, section.capacity) == ("SCH 210-05", "Dr. Test", 30)
    assert [(s.session_type, s.day_of_week, s.start_time) for s in section.ordered_sessions] == [
        ("Lecture", "Sun", time(14, 0)), ("Lab", "Tue", time(13, 0))]


def test_duplicate_section_code_is_refused(ctx):
    before = section_count()
    result = CourseSection.create(ctx["engl"].id, ctx["fall"].id, "01", "", "25", [row()])
    assert result.errors == ["Section ENGL 156-01 already exists in Fall 2026."]
    assert section_count() == before


def test_a_section_needs_at_least_one_session(ctx):
    result = CourseSection.create(ctx["sch"].id, ctx["fall"].id, "05", "", "10", [BLANK, BLANK])
    assert result.errors == ["A section needs at least 1 session."]


def test_one_invalid_session_saves_nothing(ctx):
    before = section_count()
    rows = [row(), row(day="Mon", start="12:00", end="10:00")]
    result = CourseSection.create(ctx["sch"].id, ctx["fall"].id, "05", "", "10", rows)
    assert result.errors == ["Session 2: the start time must be before the end time."]
    assert section_count() == before


def test_every_reason_is_reported(app):
    bad = {"type": "Seminar", "day": "Xyz", "start": "25:00", "end": "", "room": ""}
    result = CourseSection.create(None, 99999, "", "", "-1", [bad])
    assert result.errors == [
        "Please choose an existing course.",
        "Please choose an existing term.",
        "Section code is required.",
        CAPACITY_ERROR,
        "Session 1: type must be Lecture, Lab or Tutorial.",
        "Session 1: please pick a weekday.",
        "Session 1: start and end times are required (HH:MM).",
    ]


def test_session_validate(app):
    ok = ScheduleSession(session_type="Tutorial", day_of_week="Wed",
                         start_time=time(9, 0), end_time=time(10, 0), room="R 1")
    assert ok.validate().ok
    same = ScheduleSession(session_type="Lab", day_of_week="Wed",
                           start_time=time(9, 0), end_time=time(9, 0))
    assert same.validate().errors == ["the start time must be before the end time."]


# ----- FR-17 edit and delete ------------------------------------------------------------

def test_update_replaces_sessions_together(ctx):
    section = seeded("ENGL 156", "01")  # one Sunday lecture in the seed
    old_ids = [s.id for s in section.sessions]
    rows = [row(day="Mon", start="09:00", end="11:00"), row(type="Tutorial", day="Wed")]
    assert section.update("01", "Dr. New", "40", rows).ok
    db.session.expire_all()
    assert (section.instructor, section.capacity) == ("Dr. New", 40)
    assert [s.day_of_week for s in section.ordered_sessions] == ["Mon", "Wed"]
    assert ScheduleSession.query.filter(ScheduleSession.id.in_(old_ids)).count() == 0


def test_refused_update_keeps_the_old_section(ctx):
    section = seeded("ENGL 156", "01")
    before = [(s.day_of_week, s.start_time) for s in section.ordered_sessions]
    result = section.update("02", "Dr. New", "40", [row()])  # 02 already exists
    assert result.errors == ["Section ENGL 156-02 already exists in Fall 2026."]
    db.session.expire_all()
    assert section.section_code == "01" and section.instructor != "Dr. New"
    assert [(s.day_of_week, s.start_time) for s in section.ordered_sessions] == before


def test_delete_unused_section_removes_its_sessions(ctx):
    CourseSection.create(ctx["sch"].id, ctx["fall"].id, "05", "", "10", [row()])
    section = seeded("SCH 210", "05")
    section_id = section.id
    assert section.delete().ok
    assert CourseSection.find(section_id) is None
    assert ScheduleSession.query.filter_by(section_id=section_id).count() == 0


def test_delete_section_in_use_rejected(ctx):
    """T13: a section that is in any student plan can't be deleted (needs the planner)."""
    planner = pytest.importorskip("src.app.models.semester_plan")
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    _, plan = planner.SemesterPlan.create(student.id, ctx["fall"].id)
    section = seeded("ENGL 156", "01")
    assert plan.add_section(section, records=[]).ok
    assert section.count_plans_using() == 1
    result = section.delete()
    assert result.errors == ["ENGL 156-01 can't be deleted: it is in 1 student plan."]
    assert CourseSection.find(section.id) is not None


# ----- FR-18 capacity -----------------------------------------------------------------

def test_negative_capacity_rejected(ctx):
    """T12: capacity -1 is refused and the old value stays."""
    section = seeded("ENGL 156", "01")  # capacity 25 in the seed
    result = section.set_capacity(-1)
    assert not result.ok and result.errors == [CAPACITY_ERROR]
    db.session.expire_all()
    assert section.capacity == 25


@pytest.mark.parametrize("bad", ["abc", "2.5", "", None])
def test_non_whole_capacity_is_refused(ctx, bad):
    section = seeded("ENGL 156", "01")
    assert section.set_capacity(bad).errors == [CAPACITY_ERROR]
    db.session.expire_all()
    assert section.capacity == 25


def test_capacity_zero_or_more_is_saved(ctx):
    section = seeded("ENGL 156", "01")
    assert section.set_capacity("0").ok
    db.session.expire_all()
    assert section.capacity == 0
    assert section.set_capacity(120).ok
    db.session.expire_all()
    assert section.capacity == 120


def test_save_failure_saves_nothing(ctx, monkeypatch):
    before = section_count()

    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = CourseSection.create(ctx["sch"].id, ctx["fall"].id, "05", "", "10", [row()])
    assert result.errors == [SAVE_FAILED]
    monkeypatch.undo()
    assert section_count() == before

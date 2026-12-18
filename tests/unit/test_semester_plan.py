"""FR-04, FR-05, FR-11 SemesterPlan rules, on an in-memory database with the seeded catalog."""
from datetime import date, time, timedelta

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import (
    AcademicTerm, CompletedCourseRecord, Course, CourseSection, ScheduleSession, SemesterPlan,
)
from src.app.models.semester_plan import READ_ONLY, SAVE_FAILED
from src.app.repositories import RecordRepository, UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(course_code, section_code="01"):
    """A section from the seed data (all seeded sections are in Fall 2026)."""
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


def make_section(course_code, section_code, term, day, start, end):
    """A one-session section created for a test."""
    section = CourseSection(
        course=Course.query.filter_by(code=course_code).one(),
        term=term, section_code=section_code, instructor="Test", capacity=10,
    )
    section.sessions.append(
        ScheduleSession(session_type="Lecture", day_of_week=day,
                        start_time=time(*start), end_time=time(*end), room="R 1")
    )
    db.session.add(section)
    db.session.commit()
    return section


@pytest.fixture
def ctx(app):
    """The demo student, the seeded terms and a term that has already ended."""
    today = date.today()
    past = AcademicTerm(name="Past Term", start_date=today - timedelta(days=400),
                        end_date=today - timedelta(days=300), is_active=False)
    db.session.add(past)
    db.session.commit()
    return {
        "student": UserRepository.find_by_email(STUDENT_EMAIL),
        "fall": AcademicTerm.query.filter_by(name="Fall 2026").one(),  # the active term
        "spring": AcademicTerm.query.filter_by(name="Spring 2027").one(),
        "past": past,
    }


@pytest.fixture
def plan(ctx):
    """An empty Fall 2026 plan for the demo student."""
    result, plan = SemesterPlan.create(ctx["student"].id, ctx["fall"].id)
    assert result.ok
    return plan


def codes(plan):
    db.session.expire_all()  # read the plan back from the database
    return [f"{s.course.code}-{s.section_code}" for s in plan.ordered_sections()]


# ----- FR-04 create -----------------------------------------------------------------

def test_create_plan_for_active_term(ctx):
    result, plan = SemesterPlan.create(ctx["student"].id, ctx["fall"].id)
    assert result.ok and result.errors == []
    assert plan.term.name == "Fall 2026"
    assert plan.is_empty() and plan.is_editable()


def test_one_plan_per_student_per_term(ctx):
    _, first = SemesterPlan.create(ctx["student"].id, ctx["fall"].id)
    result, second = SemesterPlan.create(ctx["student"].id, ctx["fall"].id)
    assert result.ok and second.id == first.id
    assert len(SemesterPlan.list_for_student(ctx["student"].id)) == 1


def test_plan_for_a_future_term_is_allowed(ctx):
    result, plan = SemesterPlan.create(ctx["student"].id, ctx["spring"].id)
    assert result.ok and plan.term.name == "Spring 2027"


def test_create_plan_for_past_term_is_refused(ctx):
    result, plan = SemesterPlan.create(ctx["student"].id, ctx["past"].id)
    assert not result.ok and result.errors == [READ_ONLY]
    assert plan is None
    assert SemesterPlan.list_for_student(ctx["student"].id) == []


def test_create_plan_needs_an_existing_term(ctx):
    assert SemesterPlan.create(ctx["student"].id, None)[0].errors == ["Please choose a term."]
    assert SemesterPlan.create(ctx["student"].id, 99999)[0].errors == [
        "The selected term does not exist."]


def test_terms_for_form_hide_past_terms(ctx):
    names = [t.name for t in SemesterPlan.terms_for_form()]
    assert "Fall 2026" in names and "Spring 2027" in names
    assert "Past Term" not in names


# ----- FR-05 add ----------------------------------------------------------------------

def test_add_valid_section(plan):
    result = plan.add_section(seeded("ENGL 156"), records=[])  # ENGL 156 has no prerequisites
    assert result.ok and result.errors == []
    assert codes(plan) == ["ENGL 156-01"]


def test_add_section_rejects_duplicate_course(plan):
    """T6: a plan holds only one section of each course."""
    assert plan.add_section(seeded("ENGL 156", "01"), []).ok
    result = plan.add_section(seeded("ENGL 156", "02"), [])
    assert not result.ok
    assert result.errors == ["ENGL 156 is already in your plan."]
    assert codes(plan) == ["ENGL 156-01"]


def test_add_section_blocks_time_conflict(plan, ctx):
    """T5: an overlapping section is refused and the plan stays as it was."""
    assert plan.add_section(seeded("ENGL 156"), []).ok  # Sun 09:00-11:00
    clash = make_section("SCH 210", "09", ctx["fall"], "Sun", (10, 0), (12, 0))
    result = plan.add_section(clash, [])
    assert not result.ok
    assert result.errors == ["Conflicts with ENGL 156-01 on Sun 10:00–11:00."]
    assert codes(plan) == ["ENGL 156-01"]


def test_touching_sections_do_not_conflict(plan):
    assert plan.add_section(seeded("ENGL 156"), []).ok  # Sun 09:00-11:00
    assert plan.add_section(seeded("MATH 103"), []).ok  # Sun 11:00-13:00
    assert codes(plan) == ["ENGL 156-01", "MATH 103-01"]


def test_section_from_another_term_is_refused(plan, ctx):
    spring_section = make_section("SCH 210", "01", ctx["spring"], "Mon", (9, 0), (11, 0))
    result = plan.add_section(spring_section, [])
    assert result.errors == ["SCH 210-01 belongs to a different term."]
    assert codes(plan) == []


def test_no_records_blocks_a_course_with_prerequisites(plan):
    """UNDETERMINED blocks the add (FR-06): ENGL 157 needs ENGL 156."""
    result = plan.add_section(seeded("ENGL 157"), records=[])
    assert result.errors == [
        "Can't check prerequisites for ENGL 157 yet: add your completed courses first."]
    assert codes(plan) == []


def test_missing_prerequisite_blocks_the_add(plan, ctx):
    student = ctx["student"]
    assert CompletedCourseRecord.create(student.id, "ENGL 156", ctx["fall"].id, "F").ok
    records = RecordRepository.list_for_student(student.id)
    result = plan.add_section(seeded("ENGL 157"), records)
    assert result.errors == ["Missing prerequisite(s) for ENGL 157: ENGL 156."]
    assert codes(plan) == []


def test_met_prerequisite_allows_the_add(plan, ctx):
    student = ctx["student"]
    assert CompletedCourseRecord.create(student.id, "ENGL 156", ctx["fall"].id, "B").ok
    records = RecordRepository.list_for_student(student.id)
    assert plan.add_section(seeded("ENGL 157"), records).ok
    assert codes(plan) == ["ENGL 157-01"]


def test_every_reason_is_reported_in_order(plan, ctx):
    assert plan.add_section(seeded("ENGL 156"), []).ok  # Sun 09:00-11:00
    clash = make_section("ENGL 157", "09", ctx["fall"], "Sun", (10, 0), (12, 0))
    result = plan.add_section(clash, records=[])
    assert result.errors == [
        "Can't check prerequisites for ENGL 157 yet: add your completed courses first.",
        "Conflicts with ENGL 156-01 on Sun 10:00–11:00.",
    ]
    assert codes(plan) == ["ENGL 156-01"]


def test_save_failure_keeps_the_plan_unchanged(plan, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = plan.add_section(seeded("ENGL 156"), [])
    assert result.errors == [SAVE_FAILED]
    monkeypatch.undo()
    assert codes(plan) == []


# ----- FR-11 remove -------------------------------------------------------------------

def test_remove_section(plan):
    section = seeded("ENGL 156")
    plan.add_section(section, [])
    assert plan.remove_section(section.id).ok
    assert codes(plan) == []


def test_remove_section_not_in_plan_is_refused(plan):
    result = plan.remove_section(seeded("ENGL 156").id)
    assert result.errors == ["That section is not in your plan."]


def test_past_term_plan_is_read_only(ctx):
    old = SemesterPlan(student_id=ctx["student"].id, term=ctx["past"])
    db.session.add(old)
    db.session.commit()
    assert not old.is_editable()
    assert READ_ONLY in old.add_section(seeded("ENGL 156"), []).errors
    assert old.remove_section(seeded("ENGL 156").id).errors == [READ_ONLY]


# ----- conflicts inside a saved plan --------------------------------------------------

def test_find_all_conflicts_after_a_time_change(plan):
    """If an admin later moves a section's time (FR-17), the plan shows the clash."""
    plan.add_section(seeded("ENGL 156"), [])  # Sun 09:00-11:00
    math = seeded("MATH 103")                 # Sun 11:00-13:00 and Tue 09:00-11:00
    plan.add_section(math, [])
    assert plan.find_all_conflicts() == []
    sunday = next(s for s in math.sessions if s.day_of_week == "Sun")
    sunday.start_time = time(10, 0)
    db.session.commit()
    [conflict] = plan.find_all_conflicts()
    assert (conflict.day, conflict.start, conflict.end) == ("Sun", time(10, 0), time(11, 0))


def test_total_credits(plan):
    plan.add_section(seeded("ENGL 156"), [])  # 2 credits
    plan.add_section(seeded("MATH 103"), [])  # 3 credits
    assert plan.total_credits() == 5

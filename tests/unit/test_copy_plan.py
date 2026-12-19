"""FR-25 Copy a plan to another term (bonus): SemesterPlan.copy_to.

The seed has sections only in Fall 2026, so each test adds the Spring 2027 sections it needs.
"""
from datetime import date, time, timedelta

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import (
    AcademicTerm, CompletedCourseRecord, Course, CourseSection, ScheduleSession, SemesterPlan,
)
from src.app.models.semester_plan import SAVE_FAILED
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(code, section="01"):
    return (CourseSection.query.join(CourseSection.course)
            .filter(Course.code == code, CourseSection.section_code == section,
                    CourseSection.term.has(name="Fall 2026")).one())


def spring_section(code, section_code, day, start, end):
    spring = AcademicTerm.query.filter_by(name="Spring 2027").one()
    s = CourseSection(course=Course.query.filter_by(code=code).one(), term=spring,
                      section_code=section_code, instructor="Test", capacity=10)
    s.sessions.append(ScheduleSession(session_type="Lecture", day_of_week=day,
                                      start_time=time(*start), end_time=time(*end), room="R 2"))
    db.session.add(s)
    db.session.commit()
    return s


@pytest.fixture
def ctx(app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    spring = AcademicTerm.query.filter_by(name="Spring 2027").one()
    _, plan = SemesterPlan.create(student.id, fall.id)
    assert plan.add_section(seeded("ENGL 156"), []).ok
    assert plan.add_section(seeded("MATH 103"), []).ok
    return {"student": student, "fall": fall, "spring": spring, "plan": plan}


def codes(plan):
    db.session.expire_all()
    return [f"{s.course.code}-{s.section_code}" for s in SemesterPlan.find(plan.id).ordered_sections()]


def test_copy_plan_skips_sections_not_offered(ctx):
    """T18: ENGL 156-01 exists in Spring, MATH 103 doesn't; the source plan is unchanged."""
    spring_section("ENGL 156", "01", "Mon", (9, 0), (11, 0))
    result = ctx["plan"].copy_to(ctx["spring"].id)
    assert result.ok and result.errors == []
    assert codes(result.plan) == ["ENGL 156-01"]
    assert result.skipped == [("MATH 103-01", "MATH 103 is not offered in Spring 2027.")]
    assert codes(ctx["plan"]) == ["ENGL 156-01", "MATH 103-01"]


def test_other_section_code_is_reported(ctx):
    spring_section("ENGL 156", "01", "Mon", (9, 0), (11, 0))
    spring_section("MATH 103", "02", "Tue", (9, 0), (11, 0))
    result = ctx["plan"].copy_to(ctx["spring"].id)
    assert ("MATH 103-01", "Section 01 is not offered in Spring 2027.") in result.skipped


def test_conflict_between_copied_sections_is_skipped(ctx):
    spring_section("ENGL 156", "01", "Mon", (9, 0), (11, 0))
    spring_section("MATH 103", "01", "Mon", (10, 0), (12, 0))
    result = ctx["plan"].copy_to(ctx["spring"].id)
    assert codes(result.plan) == ["ENGL 156-01"]
    assert result.skipped == [("MATH 103-01", "Conflicts with ENGL 156-01 on Mon 10:00–11:00.")]


def test_missing_prerequisite_is_skipped(ctx):
    """CSAI 112 needs a prerequisite; with a completed record list that lacks it, it is skipped."""
    student, fall = ctx["student"], ctx["fall"]
    needs = Course.query.filter(Course.prerequisites.any()).order_by(Course.code).first()
    other = Course.query.filter(~Course.id.in_([p.id for p in needs.prerequisites] + [needs.id])).first()
    db.session.add(CompletedCourseRecord(student_id=student.id, course_id=other.id, term_id=fall.id))
    fall_section = CourseSection(course=needs, term=fall, section_code="77", instructor="T", capacity=5)
    fall_section.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Thu",
                                                 start_time=time(15, 0), end_time=time(16, 0), room="R"))
    db.session.add(fall_section)
    db.session.commit()
    ctx["plan"].sections.append(fall_section)
    db.session.commit()
    spring_section("ENGL 156", "01", "Mon", (9, 0), (11, 0))
    spring_section(needs.code, "77", "Thu", (15, 0), (16, 0))
    result = ctx["plan"].copy_to(ctx["spring"].id)
    label, reason = next(item for item in result.skipped if item[0] == f"{needs.code}-77")
    assert reason.startswith("Missing prerequisite(s):")


def test_nothing_copied_creates_no_plan(ctx):
    result = ctx["plan"].copy_to(ctx["spring"].id)
    assert not result.ok and result.plan is None
    assert result.errors == ["Nothing could be copied."]
    assert len(result.skipped) == 2
    assert SemesterPlan.find_for(ctx["student"].id, ctx["spring"].id) is None


def test_existing_target_plan_is_refused(ctx):
    SemesterPlan.create(ctx["student"].id, ctx["spring"].id)
    assert ctx["plan"].copy_to(ctx["spring"].id).errors == ["You already have a plan for Spring 2027."]


def test_same_term_and_past_term_are_refused(ctx):
    assert ctx["plan"].copy_to(ctx["fall"].id).errors == ["Choose a different term to copy this plan to."]
    past = AcademicTerm(name="Past", start_date=date.today() - timedelta(days=400),
                        end_date=date.today() - timedelta(days=300))
    db.session.add(past)
    db.session.commit()
    assert ctx["plan"].copy_to(past.id).errors == [
        "You can only copy a plan to the current or a future term."]
    assert ctx["plan"].copy_to(None).errors == ["Please choose a term."]


def test_save_failure_creates_nothing(ctx, monkeypatch):
    spring_section("ENGL 156", "01", "Mon", (9, 0), (11, 0))

    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = ctx["plan"].copy_to(ctx["spring"].id)
    monkeypatch.undo()
    assert result.plan is None and result.errors == [SAVE_FAILED]
    assert SemesterPlan.find_for(ctx["student"].id, ctx["spring"].id) is None

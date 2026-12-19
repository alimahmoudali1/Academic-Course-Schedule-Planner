"""FR-12 Change a selected course section: SemesterPlan rules, on the seeded catalog.

Seed data (Fall 2026): ENGL 156-01 Sun 09:00-11:00, ENGL 156-02 Tue 13:00-15:00,
MATH 103-01 Sun 11:00-13:00 + Tue 09:00-11:00, MATH 103-02 Mon 09:00-11:00 + Wed 11:00-13:00.
"""
from datetime import date, time, timedelta

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, ScheduleSession, SemesterPlan
from src.app.models.semester_plan import READ_ONLY, SAVE_FAILED
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


def make_section(course_code, section_code, term, day, start, end):
    section = CourseSection(course=Course.query.filter_by(code=course_code).one(), term=term,
                            section_code=section_code, instructor="Test", capacity=10)
    section.sessions.append(ScheduleSession(session_type="Lecture", day_of_week=day,
                                            start_time=time(*start), end_time=time(*end), room="R 1"))
    db.session.add(section)
    db.session.commit()
    return section


@pytest.fixture
def fall(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


@pytest.fixture
def plan(fall):
    """Fall 2026 plan with ENGL 156-01 and MATH 103-01."""
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    _, plan = SemesterPlan.create(student.id, fall.id)
    assert plan.add_section(seeded("ENGL 156"), []).ok
    assert plan.add_section(seeded("MATH 103"), []).ok
    return plan


def codes(plan):
    db.session.expire_all()
    return [f"{s.course.code}-{s.section_code}" for s in plan.ordered_sections()]


def test_change_section_replaces_in_one_step(plan):
    result = plan.change_section(seeded("ENGL 156").id, seeded("ENGL 156", "02"))
    assert result.ok and result.errors == []
    assert codes(plan) == ["ENGL 156-02", "MATH 103-01"]


def test_replace_section_keeps_old_on_conflict(plan, fall):
    """T9: a replacement that clashes with another planned course is refused; the old section stays."""
    clash = make_section("ENGL 156", "03", fall, "Sun", (11, 0), (12, 0))  # overlaps MATH 103-01
    result = plan.change_section(seeded("ENGL 156").id, clash)
    assert not result.ok
    assert result.errors == ["ENGL 156-03 conflicts with MATH 103-01 on Sun 11:00–12:00."]
    assert codes(plan) == ["ENGL 156-01", "MATH 103-01"]


def test_the_section_being_replaced_is_ignored(plan, fall):
    """A new section that overlaps only the old one is fine (FR-12: excluding the replaced section)."""
    same_time = make_section("ENGL 156", "04", fall, "Sun", (9, 0), (10, 0))
    assert plan.change_section(seeded("ENGL 156").id, same_time).ok
    assert codes(plan) == ["ENGL 156-04", "MATH 103-01"]


def test_another_course_is_refused(plan):
    result = plan.change_section(seeded("ENGL 156").id, seeded("MATH 103", "02"))
    assert result.errors == ["Choose another section of ENGL 156."]
    assert codes(plan) == ["ENGL 156-01", "MATH 103-01"]


def test_same_section_is_refused(plan):
    result = plan.change_section(seeded("ENGL 156").id, seeded("ENGL 156"))
    assert result.errors == ["ENGL 156-01 is already in your plan."]


def test_section_not_in_plan_is_refused(plan):
    result = plan.change_section(seeded("ENGL 156", "02").id, seeded("ENGL 156"))
    assert result.errors == ["That section is not in your plan."]


def test_missing_new_section_is_refused(plan):
    assert plan.change_section(seeded("ENGL 156").id, None).errors == ["That section does not exist."]


def test_section_from_another_term_is_refused(plan):
    spring = AcademicTerm.query.filter_by(name="Spring 2027").one()
    other_term = make_section("ENGL 156", "05", spring, "Thu", (9, 0), (10, 0))
    result = plan.change_section(seeded("ENGL 156").id, other_term)
    assert result.errors == ["ENGL 156-05 belongs to a different term."]


def test_past_plan_is_read_only(app):
    today = date.today()
    past = AcademicTerm(name="Past Term", start_date=today - timedelta(days=400),
                        end_date=today - timedelta(days=300), is_active=False)
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    plan = SemesterPlan(student_id=student.id, term=past)
    db.session.add_all([past, plan])
    db.session.commit()
    assert plan.change_section(1, None).errors == [READ_ONLY]


def test_save_failure_keeps_the_old_section(plan, monkeypatch):
    """FR-12 alternative / NFR-04: a failed commit rolls back, so the old section is still planned."""
    def broken_commit():
        raise SQLAlchemyError("database is down")

    old_id, new_section = seeded("ENGL 156").id, seeded("ENGL 156", "02")
    monkeypatch.setattr(db.session, "commit", broken_commit)
    result = plan.change_section(old_id, new_section)
    monkeypatch.undo()
    assert result.errors == [SAVE_FAILED]
    assert codes(plan) == ["ENGL 156-01", "MATH 103-01"]


def test_alternatives_are_marked_fits_or_conflicts(plan, fall):
    make_section("ENGL 156", "03", fall, "Sun", (11, 0), (12, 0))
    options = {f"{s.section_code}": [f"{c.section_b.course.code}-{c.section_b.section_code}" for c in conflicts]
               for s, conflicts in plan.alternatives_for(seeded("ENGL 156").course_id)}
    assert options == {"02": [], "03": ["MATH 103-01"]}


def test_no_other_section_gives_no_alternatives(fall):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    _, plan = SemesterPlan.create(student.id, fall.id)
    only_one = seeded("CSAI 112")  # the only CSAI 112 section in Fall 2026
    plan.sections.append(only_one)  # set up directly: this test is about alternatives, not FR-05
    db.session.commit()
    assert plan.alternatives_for(only_one.course_id) == []

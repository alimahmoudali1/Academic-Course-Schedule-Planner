"""FR-24 StudentDashboard.build (Design v2: T17). Expected numbers come from GRADING_SCALE."""
from datetime import time
from decimal import ROUND_HALF_UP, Decimal

import pytest

from src.app.extensions import db
from src.app.models import (
    AcademicTerm, CompletedCourseRecord, Course, CourseSection, ScheduleSession, SemesterPlan,
)
from src.app.models import student_dashboard as dashboard_module
from src.app.models.grade_scale import GRADING_SCALE
from src.app.models.student_dashboard import StudentDashboard
from src.app.repositories import GradeRepository, UserRepository
from tests.conftest import STUDENT_EMAIL

POINTS = {label: Decimal(points) for label, points, _ in GRADING_SCALE}


@pytest.fixture
def student(app):
    GradeRepository.seed()
    return UserRepository.find_by_email(STUDENT_EMAIL)


@pytest.fixture
def term(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


def add_record(student, term, code, grade):
    assert CompletedCourseRecord.create(student.id, code, term.id, grade).ok
    return Course.find_by_code(code).credits


def test_dashboard_gpa_uses_graded_records_only(student, term):
    """T17: pass/fail and blank-grade records are not in the GPA (but P still counts as completed)."""
    credits_a = add_record(student, term, "CSAI 111", "B+")
    credits_b = add_record(student, term, "ENGL 156", "A")
    credits_p = add_record(student, term, "CSAI 103", "P")
    credits_blank = add_record(student, term, "SCH 210", "")

    summary = StudentDashboard.build(student)

    quality = POINTS["B+"] * credits_a + POINTS["A"] * credits_b
    expected = (quality / (credits_a + credits_b)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    assert summary.gpa == expected
    assert summary.completed_credits == credits_a + credits_b + credits_p + credits_blank
    assert summary.record_count == 4  # every record, graded or not


def test_failed_course_is_in_the_gpa_but_not_in_completed_credits(student, term):
    credits_a = add_record(student, term, "CSAI 111", "A")
    credits_f = add_record(student, term, "ENGL 156", "F")

    summary = StudentDashboard.build(student)

    assert summary.gpa == (POINTS["A"] * credits_a / (credits_a + credits_f)).quantize(Decimal("0.01"))
    assert summary.completed_credits == credits_a
    assert summary.record_count == 2  # F is still a record


def test_no_records_means_no_gpa(student):
    summary = StudentDashboard.build(student)

    assert summary.gpa is None
    assert summary.completed_credits == 0
    assert summary.record_count == 0
    assert summary.message == dashboard_module.STEP_ADD_RECORDS


def test_only_pass_fail_records_means_no_gpa(student, term):
    credits = add_record(student, term, "CSAI 111", "P")
    summary = StudentDashboard.build(student)
    assert summary.gpa is None
    assert summary.completed_credits == credits


def test_no_plan_in_the_active_term(student, term):
    add_record(student, term, "CSAI 111", "A")

    summary = StudentDashboard.build(student)

    assert summary.active_term == term
    assert summary.plan is None
    assert (summary.planned_credits, summary.planned_courses, summary.conflicts) == (0, 0, [])
    assert summary.message == f"Create your plan for {term.name}."


def test_no_active_term_hides_the_plan(student, term, monkeypatch):
    add_record(student, term, "CSAI 111", "A")
    SemesterPlan.create(student.id, term.id)
    monkeypatch.setattr(AcademicTerm, "get_active", classmethod(lambda cls: None))

    summary = StudentDashboard.build(student)

    assert summary.active_term is None and summary.plan is None
    assert summary.message == dashboard_module.STEP_NO_TERM


def test_empty_plan_asks_for_sections(student, term):
    add_record(student, term, "CSAI 111", "A")
    SemesterPlan.create(student.id, term.id)

    summary = StudentDashboard.build(student)

    assert summary.plan is not None
    assert summary.planned_courses == 0
    assert summary.message == dashboard_module.STEP_ADD_SECTIONS


def test_plan_totals_and_conflicts(student, term):
    add_record(student, term, "CSAI 111", "A")
    _, plan = SemesterPlan.create(student.id, term.id)
    math = CourseSection.query.join(CourseSection.course).filter(Course.code == "MATH 103").first()
    clash = CourseSection(course=Course.query.filter_by(code="SCH 210").one(), term=term,
                          section_code="09", instructor="Test", capacity=10)
    clash.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Sun",
                                          start_time=time(12, 0), end_time=time(14, 0)))
    db.session.add(clash)
    plan.sections.extend([math, clash])  # directly, to get a conflict the add rule would refuse
    db.session.commit()

    summary = StudentDashboard.build(student)

    assert summary.planned_courses == 2
    assert summary.planned_credits == math.course.credits + clash.course.credits
    assert len(summary.conflicts) == 1
    assert summary.message == dashboard_module.STEP_FIX_CONFLICTS


def test_plan_without_conflicts_says_all_good(student, term):
    add_record(student, term, "CSAI 111", "A")
    _, plan = SemesterPlan.create(student.id, term.id)
    plan.sections.append(CourseSection.query.join(CourseSection.course)
                         .filter(Course.code == "MATH 103").first())
    db.session.commit()

    summary = StudentDashboard.build(student)

    assert summary.conflicts == []
    assert summary.message == dashboard_module.STEP_ALL_GOOD


def test_build_changes_nothing(student, term):
    add_record(student, term, "CSAI 111", "A")
    before = (SemesterPlan.query.count(), CompletedCourseRecord.query.count())
    StudentDashboard.build(student)
    assert (SemesterPlan.query.count(), CompletedCourseRecord.query.count()) == before

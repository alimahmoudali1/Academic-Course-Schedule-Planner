"""FR-12 Change a selected course section through PlanController (SD-3)."""
from datetime import time

import pytest

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, ScheduleSession, SemesterPlan
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(course_code, section_code="01"):
    return (CourseSection.query.join(CourseSection.course)
            .filter(Course.code == course_code, CourseSection.section_code == section_code).one())


@pytest.fixture
def plan(app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    _, plan = SemesterPlan.create(student.id, fall.id)
    assert plan.add_section(seeded("ENGL 156"), []).ok
    assert plan.add_section(seeded("MATH 103"), []).ok
    clash = CourseSection(course=seeded("ENGL 156").course, term=fall, section_code="03",
                          instructor="Test", capacity=10)
    clash.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Sun",
                                          start_time=time(11, 0), end_time=time(12, 0), room="R 1"))
    db.session.add(clash)
    db.session.commit()
    return plan


def planned(plan):
    db.session.expire_all()
    return sorted(f"{s.course.code}-{s.section_code}" for s in SemesterPlan.find(plan.id).sections)


def test_plan_page_has_change_section_buttons(student_client, plan):
    page = student_client.get(f"/plans/{plan.id}").data.decode()
    engl = seeded("ENGL 156").course_id
    assert f"/plans/{plan.id}/courses/{engl}/alternatives" in page and "Change section" in page


def test_alternatives_page_marks_fits_and_conflicts(student_client, plan):
    engl = seeded("ENGL 156").course_id
    page = student_client.get(f"/plans/{plan.id}/courses/{engl}/alternatives").data.decode()
    assert "ENGL 156-02" in page and "Fits" in page
    assert "Conflicts with MATH 103-01" in page
    assert page.count('name="new_section_id"') == 1  # only the section that fits can be chosen


def test_switch_to_a_section_that_fits(student_client, plan):
    old = seeded("ENGL 156")
    response = student_client.post(f"/plans/{plan.id}/sections/{old.id}/replace",
                                   data={"new_section_id": seeded("ENGL 156", "02").id}, follow_redirects=True)
    assert b"ENGL 156: section 01 changed to 02." in response.data
    assert planned(plan) == ["ENGL 156-02", "MATH 103-01"]


def test_conflicting_switch_keeps_the_old_section(student_client, plan):
    old = seeded("ENGL 156")
    response = student_client.post(f"/plans/{plan.id}/sections/{old.id}/replace",
                                   data={"new_section_id": seeded("ENGL 156", "03").id}, follow_redirects=True)
    assert b"ENGL 156-03 conflicts with MATH 103-01" in response.data
    assert planned(plan) == ["ENGL 156-01", "MATH 103-01"]


def test_course_not_in_plan_redirects_with_a_message(student_client, plan):
    sch = Course.query.filter_by(code="SCH 201").one()
    response = student_client.get(f"/plans/{plan.id}/courses/{sch.id}/alternatives", follow_redirects=True)
    assert b"That course is not in your plan." in response.data


def test_another_students_plan_returns_403(admin_client, student_client, plan):
    from src.app.models import Student
    other = Student(university_id="202499997", full_name="Other", email="other3@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add(other)
    db.session.commit()
    other_client = student_client.application.test_client()
    other_client.post("/login", data={"email": "other3@zewailcity.edu.eg", "password": "Other@2026"})
    engl = seeded("ENGL 156")
    assert other_client.get(f"/plans/{plan.id}/courses/{engl.course_id}/alternatives").status_code == 403
    assert other_client.post(f"/plans/{plan.id}/sections/{engl.id}/replace",
                             data={"new_section_id": seeded("ENGL 156", "02").id}).status_code == 403
    assert admin_client.get(f"/plans/{plan.id}/courses/{engl.course_id}/alternatives").status_code == 403

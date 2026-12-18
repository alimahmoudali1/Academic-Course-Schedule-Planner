"""Integration tests for FR-08 (weekly timetable) through the routes (PlanController)."""
from datetime import time

import pytest

from src.app.extensions import db
from src.app.models import (
    AcademicTerm, Course, CourseSection, ScheduleSession, SemesterPlan, Student, User,
)
from tests.conftest import STUDENT_EMAIL


@pytest.fixture
def data(app):
    other = Student(university_id="202499997", full_name="Other Student",
                    email="other3@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add(other)
    db.session.commit()
    return {
        "student": User.find_by_email(STUDENT_EMAIL),
        "other": other,
        "fall": AcademicTerm.query.filter_by(name="Fall 2026").one(),
    }


def section(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


def make_plan(student, term, *sections):
    """A saved plan with these sections (set up directly, so a test can build a clash)."""
    _, plan = SemesterPlan.create(student.id, term.id)
    plan.sections.extend(sections)
    db.session.commit()
    return plan


def clashing_section(term):
    """ENGL 157-99 on Sun 10:00-11:00: overlaps ENGL 156-01 (Sun 09:00-11:00)."""
    extra = CourseSection(course=Course.query.filter_by(code="ENGL 157").one(), term=term,
                          section_code="99", instructor="TBA", capacity=0)
    extra.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Sun",
                                          start_time=time(10, 0), end_time=time(11, 0), room="R 9"))
    db.session.add(extra)
    db.session.commit()
    return extra


def sidebar(page):
    return page[page.index(b'<aside class="sidebar">'):page.index(b"</aside>")]


# ----- FR-08 ------------------------------------------------------------------------

def test_timetable_shows_the_owners_sessions(student_client, data):
    plan = make_plan(data["student"], data["fall"], section("ENGL 156"))
    response = student_client.get(f"/plans/{plan.id}/timetable")
    assert response.status_code == 200
    page = response.data
    assert b"Weekly Timetable" in page
    assert b"ENGL 156-01" in page and b"Lecture" in page and b"R 101" in page
    assert b"09:00\xe2\x80\x9311:00" in page  # the session's time range (en dash)
    assert b"No conflicts" in page


def test_timetable_of_an_empty_plan(student_client, data):
    plan = make_plan(data["student"], data["fall"])
    page = student_client.get(f"/plans/{plan.id}/timetable").data
    assert b"Add courses to see your week" in page


def test_timetable_outlines_conflicts_and_names_the_clashing_course(student_client, data):
    plan = make_plan(data["student"], data["fall"], section("ENGL 156"), clashing_section(data["fall"]))
    page = student_client.get(f"/plans/{plan.id}/timetable").data
    assert b"1 conflict" in page
    assert b"tt-conflict" in page
    assert b"Clashes with ENGL 157-99" in page and b"Clashes with ENGL 156-01" in page


def test_timetable_of_another_students_plan_is_403(student_client, admin_client, data):
    theirs = make_plan(data["other"], data["fall"], section("ENGL 156"))
    assert student_client.get(f"/plans/{theirs.id}/timetable").status_code == 403
    assert student_client.get("/plans/99999/timetable").status_code == 403
    assert admin_client.get(f"/plans/{theirs.id}/timetable").status_code == 403


def test_timetable_requires_login(client, data):
    plan = make_plan(data["student"], data["fall"])
    response = client.get(f"/plans/{plan.id}/timetable")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_sidebar_links_the_timetable_only_on_plan_pages(student_client, data):
    plan = make_plan(data["student"], data["fall"])
    link = f'href="/plans/{plan.id}/timetable"'.encode()
    assert link in sidebar(student_client.get(f"/plans/{plan.id}").data)
    assert b"Weekly Timetable" not in sidebar(student_client.get("/courses/").data)

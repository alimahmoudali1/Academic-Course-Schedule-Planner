"""Integration tests for FR-04, FR-05 and FR-11 through the routes (PlanController)."""
from datetime import date, time, timedelta

import pytest

from src.app.extensions import db
from src.app.models import (
    AcademicTerm, Course, CourseSection, ScheduleSession, SemesterPlan, Student,
)
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


@pytest.fixture
def data(app):
    today = date.today()
    past = AcademicTerm(name="Past Term", start_date=today - timedelta(days=400),
                        end_date=today - timedelta(days=300), is_active=False)
    other = Student(university_id="202499998", full_name="Other Student",
                    email="other2@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add_all([past, other])
    db.session.commit()
    return {
        "student": UserRepository.find_by_email(STUDENT_EMAIL),
        "other": other,
        "fall": AcademicTerm.query.filter_by(name="Fall 2026").one(),
        "past": past,
    }


def section_id(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
        .id
    )


def create_plan(client, term_id):
    response = client.post("/plans", data={"term_id": term_id})
    assert response.status_code == 302
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


# ----- access -----------------------------------------------------------------------

def test_plans_require_login(client, data):
    response = client.get("/plans/new")
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_admin_gets_403(admin_client, data):
    assert admin_client.get("/plans/new").status_code == 403


def test_navbar_links_to_my_plan(student_client, data):
    assert b'href="/plans/new"' in student_client.get("/courses/").data


def test_another_students_plan_returns_403(student_client, data):
    _, theirs = SemesterPlan.create(data["other"].id, data["fall"].id)
    assert student_client.get(f"/plans/{theirs.id}").status_code == 403
    assert student_client.post(f"/plans/{theirs.id}/sections",
                               data={"section_id": section_id("ENGL 156")}).status_code == 403
    assert student_client.get("/plans/99999").status_code == 403


# ----- FR-04 ------------------------------------------------------------------------

def test_create_plan_and_open_it(student_client, data):
    page = student_client.get("/plans/new").data
    assert b"Fall 2026" in page and b"Past Term" not in page
    plan_id = create_plan(student_client, data["fall"].id)
    page = student_client.get(f"/plans/{plan_id}").data
    assert b"Plan for Fall 2026 created." in page
    assert b"Your plan is empty. Add sections from the course catalog." in page


def test_second_create_opens_the_existing_plan(student_client, data):
    first = create_plan(student_client, data["fall"].id)
    second = create_plan(student_client, data["fall"].id)
    assert first == second
    page = student_client.get(f"/plans/{second}").data
    assert b"You already have a plan for Fall 2026, so it was opened." in page


def test_past_term_is_refused(student_client, data):
    response = student_client.post("/plans", data={"term_id": data["past"].id})
    assert response.status_code == 400
    assert b"Plans for past terms are read-only." in response.data
    assert SemesterPlan.list_for_student(data["student"].id) == []


# ----- FR-05 and FR-11 ----------------------------------------------------------------

def test_add_and_remove_a_section(student_client, data):
    plan_id = create_plan(student_client, data["fall"].id)
    engl = section_id("ENGL 156")
    page = student_client.post(f"/plans/{plan_id}/sections", data={"section_id": engl},
                               follow_redirects=True).data
    assert b"ENGL 156-01 added to your plan." in page
    assert b"2 credit hours" in page

    page = student_client.post(f"/plans/{plan_id}/sections/{engl}/delete",
                               follow_redirects=True).data
    assert b"Section removed from your plan." in page
    assert b"Your plan is empty." in page


def test_refused_add_shows_the_reason(student_client, data):
    plan_id = create_plan(student_client, data["fall"].id)
    page = student_client.post(f"/plans/{plan_id}/sections",
                               data={"section_id": section_id("ENGL 157")},
                               follow_redirects=True).data
    assert b"add your completed courses first" in page
    db.session.expire_all()
    assert SemesterPlan.find(plan_id).is_empty()


def test_conflict_is_refused_through_the_route(student_client, data):
    plan_id = create_plan(student_client, data["fall"].id)
    student_client.post(f"/plans/{plan_id}/sections",
                        data={"section_id": section_id("MATH 103")})  # Sun 11:00-13:00
    clash = CourseSection(course=Course.query.filter_by(code="SCH 210").one(), term=data["fall"],
                          section_code="09", instructor="Test", capacity=10)
    clash.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Sun",
                                          start_time=time(12, 0), end_time=time(14, 0)))
    db.session.add(clash)
    db.session.commit()
    page = student_client.post(f"/plans/{plan_id}/sections", data={"section_id": clash.id},
                               follow_redirects=True).get_data(as_text=True)
    assert "Conflicts with MATH 103-01 on Sun 12:00–13:00." in page
    db.session.expire_all()
    assert [s.course.code for s in SemesterPlan.find(plan_id).sections] == ["MATH 103"]


def test_course_page_has_add_to_plan_for_students_only(student_client, admin_client, data):
    engl = Course.query.filter_by(code="ENGL 156").one()
    student_page = student_client.get(f"/courses/{engl.id}").data
    assert b"Add to plan" in student_page and b'action="/plans/add"' in student_page
    assert b"Add to plan" not in admin_client.get(f"/courses/{engl.id}").data


def test_add_from_catalog_without_a_plan_asks_to_create_one(student_client, data):
    response = student_client.post("/plans/add", data={"section_id": section_id("ENGL 156")})
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/plans/new")


def test_add_from_catalog_adds_to_the_term_plan(student_client, data):
    plan_id = create_plan(student_client, data["fall"].id)
    response = student_client.post("/plans/add", data={"section_id": section_id("ENGL 156")})
    assert response.headers["Location"].endswith(f"/plans/{plan_id}")
    db.session.expire_all()
    assert [s.course.code for s in SemesterPlan.find(plan_id).sections] == ["ENGL 156"]

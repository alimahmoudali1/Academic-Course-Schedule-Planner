"""FR-15 View semester planning history through PlanController.view_history (UC-13)."""
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, SemesterPlan
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


@pytest.fixture
def plans(app):
    """A past-term plan (read-only) and a Fall 2026 plan with 2 courses (5 credits)."""
    today = date.today()
    past = AcademicTerm(name="Spring 2025", start_date=today - timedelta(days=500),
                        end_date=today - timedelta(days=400), is_active=False)
    db.session.add(past)
    db.session.commit()
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    _, current = SemesterPlan.create(student.id, fall.id)
    for code in ("ENGL 156", "MATH 103"):  # 2 + 3 credits, no prerequisites, no clash
        section = (CourseSection.query.join(CourseSection.course)
                   .filter(Course.code == code, CourseSection.section_code == "01").one())
        assert current.add_section(section, []).ok
    old = SemesterPlan(student_id=student.id, term=past)  # a past plan can't be created through FR-04
    db.session.add(old)
    db.session.commit()
    return {"current": current, "old": old}


def test_history_lists_plans_newest_term_first(student_client, plans):
    page = student_client.get("/plans").data.decode()
    assert page.index("Fall 2026") < page.index("Spring 2025")
    assert "Planning History" in page


def test_history_shows_course_count_and_credits(student_client, plans):
    page = student_client.get("/plans").data.decode()
    row = page[page.index("Fall 2026"):page.index("Spring 2025")]
    assert "<td>2</td>" in row and "<td>5</td>" in row
    assert "Current" in row


def test_past_plan_is_marked_and_opens_read_only(student_client, plans):
    page = student_client.get("/plans").data.decode()
    assert "Past · read-only" in page
    plan_page = student_client.get(f"/plans/{plans['old'].id}").data.decode()
    assert "Plans for past terms are read-only." in plan_page
    assert "Add a section" not in plan_page and "Remove" not in plan_page


def test_no_plans_shows_create_button(student_client):
    page = student_client.get("/plans").data.decode()
    assert "You haven't created a plan yet." in page
    assert 'href="/plans/new"' in page


def test_sidebar_links_to_planning_history(student_client):
    assert b'href="/plans"' in student_client.get("/courses/").data


def test_admin_gets_403(admin_client):
    assert admin_client.get("/plans").status_code == 403


def test_history_requires_login(client):
    response = client.get("/plans")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_load_failure_shows_retry(student_client, monkeypatch):
    def broken(*args, **kwargs):
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(SemesterPlan, "list_for_student", classmethod(lambda cls, sid: broken()))
    response = student_client.get("/plans")
    assert response.status_code == 503
    assert b"We couldn't load your plans." in response.data and b"Retry" in response.data

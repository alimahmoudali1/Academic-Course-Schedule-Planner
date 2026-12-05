"""Integration tests for the admin pages: FR-16, FR-17, FR-18 and NFR-03 (admin routes are ADMIN only)."""
import re

import pytest

from src.app.models import AcademicTerm, Course, CourseSection
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, log_in


def admin_urls(app):
    """Every admin URL with its methods, ids filled with 1 (NFR-03 test)."""
    urls = []
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/admin"):
            url = re.sub(r"<[^>]+>", "1", rule.rule)
            for method in sorted(rule.methods & {"GET", "POST"}):
                urls.append((method, url))
    assert urls, "no admin routes registered"
    return urls


def seeded_section(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


@pytest.fixture
def fall(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


# ----- NFR-03 access ------------------------------------------------------------------

def test_every_admin_route_returns_403_for_a_student(app, student_client):
    for method, url in admin_urls(app):
        response = student_client.open(url, method=method)
        assert response.status_code == 403, (method, url)


def test_admin_routes_need_login(app, client):
    for method, url in admin_urls(app):
        response = client.open(url, method=method)
        assert response.status_code == 302, (method, url)
        assert "/login?next=" in response.headers["Location"]


def test_admin_login_opens_manage_courses(client):
    response = log_in(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert response.headers["Location"].endswith("/admin")
    page = client.get("/admin", follow_redirects=True).data
    assert b"Manage Courses" in page and b"ENGL 156" in page


def test_navbar_shows_admin_link(admin_client):
    assert b'href="/admin"' in admin_client.get("/admin/courses").data


# ----- FR-16 courses ------------------------------------------------------------------

def test_add_edit_and_delete_a_course(admin_client):
    form = {"code": "test101", "title": "Testing", "department": "CSAI", "credits": "3",
            "description": ""}
    page = admin_client.post("/admin/courses/new", data=form, follow_redirects=True).data
    assert b"Course TEST 101 added." in page
    course = Course.find_by_code("TEST 101")

    form.update(title="Testing Again", credits="4")
    page = admin_client.post(f"/admin/courses/{course.id}/edit", data=form,
                             follow_redirects=True).data
    assert b"Course TEST 101 updated." in page and b"Testing Again" in page

    page = admin_client.post(f"/admin/courses/{course.id}/delete", follow_redirects=True).data
    assert b"Course TEST 101 deleted." in page
    assert Course.find_by_code("TEST 101") is None


def test_refused_course_form_shows_every_reason(admin_client):
    response = admin_client.post("/admin/courses/new", data={
        "code": "csai203", "title": "", "department": "CSAI", "credits": "9"})
    assert response.status_code == 400
    page = response.get_data(as_text=True)
    assert "Course CSAI 203 already exists." in page
    assert "Title is required." in page
    assert "Credits must be a whole number from 1 to 6." in page
    assert 'value="csai203"' in page  # what the admin typed is kept


def test_blocked_course_delete_names_what_uses_it(admin_client):
    engl = Course.find_by_code("ENGL 156")
    page = admin_client.post(f"/admin/courses/{engl.id}/delete",
                             follow_redirects=True).get_data(as_text=True)
    assert "ENGL 156 has 2 sections." in page
    assert "ENGL 156 is a prerequisite of" in page
    assert Course.find_by_code("ENGL 156") is not None


def test_unknown_course_is_404(admin_client):
    assert admin_client.get("/admin/courses/99999/edit").status_code == 404


# ----- FR-17 sections -----------------------------------------------------------------

def test_sections_page_shows_the_active_term(admin_client):
    page = admin_client.get("/admin/sections").data
    assert b"ENGL 156-01" in page and b"Fall 2026" in page


def test_create_a_section_with_sessions(admin_client, fall):
    sch = Course.find_by_code("SCH 210")
    page = admin_client.post("/admin/sections/new", data={
        "course_id": sch.id, "term_id": fall.id, "section_code": "07",
        "instructor": "Dr. Test", "capacity": "20",
        "session_type": ["Lecture", "Lab", "Lecture"],
        "session_day": ["Sun", "Tue", ""],
        "session_start": ["14:00", "09:00", ""],
        "session_end": ["16:00", "11:00", ""],
        "session_room": ["R 9", "Lab 2", ""],
    }, follow_redirects=True).data
    assert b"Section saved with its sessions." in page
    section = seeded_section("SCH 210", "07")
    assert [s.day_of_week for s in section.ordered_sessions] == ["Sun", "Tue"]


def test_refused_section_form_saves_nothing(admin_client, fall):
    sch = Course.find_by_code("SCH 210")
    before = CourseSection.query.count()
    response = admin_client.post("/admin/sections/new", data={
        "course_id": sch.id, "term_id": fall.id, "section_code": "07",
        "instructor": "", "capacity": "-3",
        "session_type": ["Lecture"], "session_day": ["Mon"],
        "session_start": ["12:00"], "session_end": ["10:00"], "session_room": [""],
    })
    assert response.status_code == 400
    page = response.get_data(as_text=True)
    assert "Capacity must be a whole number of 0 or more." in page
    assert "Session 1: the start time must be before the end time." in page
    assert CourseSection.query.count() == before


def test_edit_a_section(admin_client):
    section = seeded_section("ENGL 156", "01")
    page = admin_client.post(f"/admin/sections/{section.id}/edit", data={
        "section_code": "01", "instructor": "Dr. New", "capacity": "30",
        "session_type": ["Lecture"], "session_day": ["Mon"],
        "session_start": ["09:00"], "session_end": ["11:00"], "session_room": ["R 5"],
    }, follow_redirects=True).data
    assert b"Section ENGL 156-01 updated." in page and b"Dr. New" in page


def test_delete_an_unused_section(admin_client, fall):
    sch = Course.find_by_code("SCH 210")
    CourseSection.create(sch.id, fall.id, "08", "", "5",
                         [{"type": "Lecture", "day": "Thu", "start": "09:00", "end": "10:00", "room": ""}])
    section = seeded_section("SCH 210", "08")
    page = admin_client.post(f"/admin/sections/{section.id}/delete", follow_redirects=True).data
    assert b"Section SCH 210-08 deleted." in page


# ----- FR-18 capacity -----------------------------------------------------------------

def test_set_capacity_through_the_route(admin_client):
    section = seeded_section("ENGL 156", "01")
    page = admin_client.post(f"/admin/sections/{section.id}/capacity", data={"capacity": "-1"},
                             follow_redirects=True).data
    assert b"Capacity must be a whole number of 0 or more." in page
    page = admin_client.post(f"/admin/sections/{section.id}/capacity", data={"capacity": "35"},
                             follow_redirects=True).data
    assert b"Capacity of ENGL 156-01 set to 35." in page

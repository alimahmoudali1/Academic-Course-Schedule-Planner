"""Integration tests for FR-24 Student Dashboard (UC-25): GET /dashboard."""
import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.models import AcademicTerm, CompletedCourseRecord, SemesterPlan
from src.app.models.student_dashboard import StudentDashboard
from src.app.repositories import GradeRepository, UserRepository
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, STUDENT_EMAIL, STUDENT_PASSWORD, log_in


@pytest.fixture
def student(app):
    GradeRepository.seed()
    return UserRepository.find_by_email(STUDENT_EMAIL)


@pytest.fixture
def term(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


# ----- access ----------------------------------------------------------------------

def test_student_lands_on_the_dashboard_after_login(client):
    response = log_in(client, STUDENT_EMAIL, STUDENT_PASSWORD)
    assert response.headers["Location"].endswith("/dashboard")
    assert client.get("/dashboard").status_code == 200


def test_login_page_redirects_a_logged_in_student_to_the_dashboard(student_client):
    assert student_client.get("/login").headers["Location"].endswith("/dashboard")


def test_admin_still_lands_on_manage_courses(client):
    response = log_in(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert response.headers["Location"].endswith("/admin")


def test_guest_is_sent_to_login(client):
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_admin_gets_403(admin_client):
    assert admin_client.get("/dashboard").status_code == 403


# ----- content ---------------------------------------------------------------------

def test_new_student_sees_empty_states(student_client, student):
    page = student_client.get("/dashboard").get_data(as_text=True)

    assert "No GPA yet" in page
    assert 'href="/records"' in page  # link to Completed Courses
    assert "No plan for Fall 2026 yet" in page
    assert 'href="/plans/new"' in page and "Create plan" in page
    assert "Add your completed courses" in page  # Next step


def test_student_with_records_and_a_plan(student_client, student, term):
    CompletedCourseRecord.create(student.id, "CSAI 111", term.id, "A")
    _, plan = SemesterPlan.create(student.id, term.id)

    page = student_client.get("/dashboard").get_data(as_text=True)

    assert "4.00" in page and "No GPA yet" not in page
    assert "1 completed course ·" in page  # record count (SRS v2 FR-24)
    assert 'href="/records/gpa"' in page  # GPA Calculator link
    assert f'href="/plans/{plan.id}"' in page and "Open plan" in page
    assert "Create plan" not in page
    assert "No conflicts" in page
    assert "Your plan is empty" in page  # Next step


def test_no_active_term_hides_the_plan_card(student_client, student, monkeypatch):
    monkeypatch.setattr(AcademicTerm, "get_active", classmethod(lambda cls: None))

    page = student_client.get("/dashboard").get_data(as_text=True)

    assert "Create plan" not in page and "Open plan" not in page
    assert "No GPA yet" in page


def test_sidebar_has_dashboard_first_for_students_only(student_client, admin_client):
    student_page = student_client.get("/courses/").get_data(as_text=True)
    admin_page = admin_client.get("/admin", follow_redirects=True).get_data(as_text=True)

    assert 'href="/dashboard"' in student_page
    assert student_page.index('href="/dashboard"') < student_page.index('href="/courses/"')
    assert "Manage Courses" in admin_page  # the admin sidebar is there ...
    assert 'href="/dashboard"' not in admin_page  # ... without the student link


def test_home_page_offers_the_dashboard_to_students(student_client, client):
    assert 'href="/dashboard"' in student_client.get("/").get_data(as_text=True)
    assert 'href="/dashboard"' not in client.get("/").get_data(as_text=True)


# ----- failure ---------------------------------------------------------------------

def test_database_error_shows_retry_with_503(student_client, monkeypatch):
    def broken(student):
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(StudentDashboard, "build", staticmethod(broken))

    response = student_client.get("/dashboard")
    page = response.get_data(as_text=True)

    assert response.status_code == 503
    assert "We couldn&#39;t load your dashboard." in page or "We couldn't load your dashboard." in page
    assert 'href="/dashboard"' in page and "Retry" in page


def test_quick_links(student_client, student, term):
    page = student_client.get("/dashboard").get_data(as_text=True)
    for href in ('href="/courses/"', 'href="/plans/new"', 'href="/records/gpa"'):
        assert href in page
    assert "Weekly Timetable</a>" not in page.split("Quick links")[1]  # no plan yet, no timetable link

    _, plan = SemesterPlan.create(student.id, term.id)
    page = student_client.get("/dashboard").get_data(as_text=True)
    assert f'href="/plans/{plan.id}/timetable"' in page.split("Quick links")[1]


def test_record_count_counts_every_record(student_client, student, term):
    for code, grade in (("CSAI 111", "A"), ("ENGL 156", "P"), ("SCH 210", "")):
        CompletedCourseRecord.create(student.id, code, term.id, grade)
    assert "3 completed courses ·" in student_client.get("/dashboard").get_data(as_text=True)

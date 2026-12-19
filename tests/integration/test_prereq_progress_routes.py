"""Integration tests for FR-14 View Prerequisite Progress (UC-12) on GET /courses/<id>."""
import pytest

from src.app.models import AcademicTerm, CompletedCourseRecord, Course, SemesterPlan
from src.app.repositories import GradeRepository, UserRepository
from tests.conftest import STUDENT_EMAIL


@pytest.fixture
def student(app):
    GradeRepository.seed()
    return UserRepository.find_by_email(STUDENT_EMAIL)


def record(student, code, grade):
    term = AcademicTerm.query.filter_by(name="Fall 2026").one()
    assert CompletedCourseRecord.create(student.id, code, term.id, grade).ok


def details(client, code):
    course = Course.query.filter_by(code=code).one()
    return client.get(f"/courses/{course.id}").get_data(as_text=True)


def test_met_and_missing_for_the_student(student_client, student):
    record(student, "CSAI 103", "A")  # CSAI 204 needs CSAI 103 and CSAI 201

    page = details(student_client, "CSAI 204")

    assert "Missing: CSAI 201" in page
    assert page.count('badge badge-success">Met<') == 1
    assert page.count('badge badge-error">Missing<') == 1


def test_all_met_shows_prerequisites_met(student_client, student):
    record(student, "CSAI 103", "B")
    record(student, "CSAI 201", "P")

    page = details(student_client, "CSAI 204")

    assert "Prerequisites met" in page
    assert 'badge-error">Missing<' not in page


def test_failed_prerequisite_is_missing(student_client, student):
    record(student, "CSAI 103", "F")
    record(student, "CSAI 201", "A")
    assert "Missing: CSAI 103" in details(student_client, "CSAI 204")


def test_no_prerequisites(student_client, student):
    assert "No prerequisites" in details(student_client, "CSAI 111")


def test_no_records_asks_to_add_them_with_a_link(student_client, student):
    page = details(student_client, "CSAI 204")

    assert "Can&#39;t check yet: add your completed courses" in page or \
        "Can't check yet: add your completed courses" in page
    assert 'href="/records"' in page
    assert "Met<" not in page and 'Missing<' not in page


def test_admin_view_is_unaffected(admin_client, student):
    record(student, "CSAI 103", "A")

    page = details(admin_client, "CSAI 204")

    assert "CSAI 201" in page and "CSAI 103" in page  # plain list, as before FR-14
    assert "Met<" not in page and "Can't check yet" not in page and "Missing:" not in page


def test_viewing_progress_never_changes_a_plan(student_client, student):
    before = SemesterPlan.query.count()
    record(student, "CSAI 103", "A")
    details(student_client, "CSAI 204")
    assert SemesterPlan.query.count() == before

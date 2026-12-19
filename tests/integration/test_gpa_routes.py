"""Integration tests for FR-10 Calculate GPA (UC-15): GET and POST /records/gpa.

Expected numbers come from GRADING_SCALE (SRS v1.1, Appendix A), never from the mockup.
"""
from decimal import ROUND_HALF_UP, Decimal

import pytest

from src.app.extensions import db
from src.app.models import AcademicTerm, CompletedCourseRecord, Course
from src.app.models.grade_scale import GRADING_SCALE
from src.app.repositories import GradeRepository, RecordRepository, UserRepository
from tests.conftest import STUDENT_EMAIL

POINTS = {label: Decimal(points) for label, points, _ in GRADING_SCALE}
URL = "/records/gpa"


def gpa_of(*rows):
    """Expected GPA for (credits, grade) pairs, from the scale, rounded half up."""
    quality = sum(POINTS[grade] * credits for credits, grade in rows)
    return (quality / sum(credits for credits, _ in rows)).quantize(Decimal("0.01"), ROUND_HALF_UP)


@pytest.fixture
def student(app):
    GradeRepository.seed()
    return UserRepository.find_by_email(STUDENT_EMAIL)


@pytest.fixture
def term(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


def add_record(student, term, code, grade):
    """Save a record; the course's own credits are used, so return them for the expectation."""
    result = CompletedCourseRecord.create(student.id, code, term.id, grade)
    assert result.ok, result.errors
    return Course.find_by_code(code).credits


def post(client, what_if=(), action="calculate"):
    data = {"action": action, "whatif_credits": [c for c, _ in what_if],
            "whatif_grade": [g for _, g in what_if]}
    return client.post(URL, data=data)


# ----- access ----------------------------------------------------------------------

def test_gpa_requires_login(client):
    response = client.get(URL)
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_admin_gets_403_on_get_and_post(admin_client):
    assert admin_client.get(URL).status_code == 403
    assert admin_client.post(URL, data={}).status_code == 403


def test_endpoint_name_and_sidebar_link(student_client, app):
    assert "records.calculate_gpa" in app.view_functions
    assert b'href="/records/gpa"' in student_client.get("/records").data


# ----- the page lists the graded records -------------------------------------------

def test_lists_graded_records_and_computes_the_gpa(student_client, student, term):
    credits_a = add_record(student, term, "CSAI 111", "B+")
    credits_b = add_record(student, term, "ENGL 156", "A")

    page = student_client.get(URL).get_data(as_text=True)

    assert "CSAI 111" in page and "ENGL 156" in page
    assert str(gpa_of((credits_a, "B+"), (credits_b, "A"))) in page
    assert "includes what-if rows" not in page  # nothing typed yet


def test_pass_fail_record_is_listed_but_not_counted(student_client, student, term):
    credits = add_record(student, term, "CSAI 111", "A")
    add_record(student, term, "ENGL 156", "P")

    response = student_client.get(URL)
    page = response.get_data(as_text=True)

    assert "Pass/fail · not counted" in page
    assert str(gpa_of((credits, "A"))) in page
    assert f"<dd>{credits}</dd>" in page  # total credits: the P course is not in it


def test_record_without_grade_is_skipped(student_client, student, term):
    credits = add_record(student, term, "CSAI 111", "A")
    add_record(student, term, "ENGL 156", "")

    page = student_client.get(URL).get_data(as_text=True)

    assert "No grade yet" in page
    assert f"<dd>{credits}</dd>" in page


def test_no_records_shows_no_graded_rows_message(student_client, student):
    page = student_client.get(URL).get_data(as_text=True)

    assert "Add at least one graded course" in page
    assert 'class="card result-card"' not in page  # no GPA card
    assert "You haven&#39;t added any completed courses yet." in page or \
        "You haven't added any completed courses yet." in page


# ----- what-if rows ----------------------------------------------------------------

def test_what_if_row_changes_the_gpa_and_is_not_saved(student_client, student, term):
    credits = add_record(student, term, "CSAI 111", "B+")
    before = RecordRepository.list_for_student(student.id)

    response = post(student_client, [("3", "A")])
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert str(gpa_of((credits, "B+"), (3, "A"))) in page
    assert "includes what-if rows" in page
    # not saved: same records as before, and a fresh GET shows the GPA without the row
    db.session.expire_all()
    assert [r.id for r in RecordRepository.list_for_student(student.id)] == [r.id for r in before]
    assert str(gpa_of((credits, "B+"))) in student_client.get(URL).get_data(as_text=True)


def test_what_if_only_works_without_any_record(student_client, student):
    page = post(student_client, [("4", "A"), ("2", "P")]).get_data(as_text=True)
    assert str(gpa_of((4, "A"))) in page


def test_rounding_half_up_through_the_page(student_client, student):
    # 3.30*3 + 4.00*2 + 3.70*3 = 29.00; 29.00 / 8 = 3.625 -> 3.63
    page = post(student_client, [("3", "B+"), ("2", "A"), ("3", "A-")]).get_data(as_text=True)
    assert "3.625" in page and "3.63" in page


@pytest.mark.parametrize("credits", ["0", "-1", "x", "2.5"])
def test_invalid_credits_highlight_the_row(student_client, student, credits):
    response = post(student_client, [("3", "A"), (credits, "B")])
    page = response.get_data(as_text=True)

    assert response.status_code == 400
    assert page.count("row-invalid") >= 1
    assert "Fix this row" in page
    assert "Credits must be a whole number greater than 0." in page
    assert 'class="card result-card"' not in page  # no GPA while a row is wrong


def test_unknown_grade_is_a_row_error(student_client, student):
    # The drop-down never offers "Z", but a hand-made POST can send it.
    response = student_client.post(URL, data={"action": "calculate", "whatif_credits": ["3"],
                                              "whatif_grade": ["Z"]})
    page = response.get_data(as_text=True)

    assert response.status_code == 400
    assert "Choose a grade from the grading scale." in page
    assert "Fix this row" in page


def test_only_the_bad_row_is_highlighted_and_typed_values_are_kept(student_client, student):
    page = post(student_client, [("3", "A"), ("x", "B")]).get_data(as_text=True)

    assert page.count('class="row-invalid"') == 1
    assert 'value="x"' in page  # what the student typed is still in the box
    assert page.count("Fix this row") == 1


def test_only_pass_fail_what_if_rows_give_no_gpa(student_client, student):
    response = post(student_client, [("3", "P")])
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Add at least one graded course" in page
    assert 'class="card result-card"' not in page


def test_add_row_shows_one_more_row_and_calculates_nothing(student_client, student, term):
    add_record(student, term, "CSAI 111", "A")

    page = post(student_client, [("3", "B")], action="add_row").get_data(as_text=True)

    assert page.count('name="whatif_credits"') == 2
    assert 'class="card result-card"' not in page
    assert "Fix this row" not in page


def test_blank_what_if_rows_are_ignored(student_client, student, term):
    credits = add_record(student, term, "CSAI 111", "A")
    response = post(student_client, [("", ""), ("", "")])

    assert response.status_code == 200
    assert str(gpa_of((credits, "A"))) in response.get_data(as_text=True)


def test_what_if_rows_are_capped(student_client, student):
    response = post(student_client, [("3", "A")] * 60)
    assert response.get_data(as_text=True).count('name="whatif_credits"') == 20


def test_another_students_records_are_not_shown(student_client, student, term):
    from src.app.models import Student
    other = Student(university_id="202499999", full_name="Other Student", email="other@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add(other)
    db.session.commit()
    CompletedCourseRecord.create(other.id, "ENGL 156", term.id, "A")

    page = student_client.get(URL).get_data(as_text=True)

    assert "ENGL 156" not in page
    assert "Add at least one graded course" in page


def test_records_page_links_to_the_calculator(student_client, student):
    assert 'href="/records/gpa"' in student_client.get("/records").get_data(as_text=True)

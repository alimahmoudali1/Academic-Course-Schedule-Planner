"""Integration tests for FR-13 Manage Completed Course Records (UC-11) through the routes."""
from datetime import date, timedelta

import pytest

from src.app.extensions import db
from src.app.models import AcademicTerm, CompletedCourseRecord, Student
from src.app.repositories import GradeRepository, RecordRepository
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL

EMPTY_STATE = b"You haven't added any completed courses yet."


@pytest.fixture
def data(app):
    GradeRepository.seed()
    today = date.today()
    future = AcademicTerm(name="Future Term", start_date=today + timedelta(days=300),
                          end_date=today + timedelta(days=400))
    other = Student(university_id="202499999", full_name="Other Student",
                    email="other@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add_all([future, other])
    db.session.commit()
    return {
        "student": UserRepository.find_by_email(STUDENT_EMAIL),
        "other": other,
        "fall": AcademicTerm.query.filter_by(name="Fall 2026").one(),  # already started
        "future": future,
    }


def add(client, code, term_id, grade=""):
    return client.post("/records", data={"course_code": code, "term_id": term_id, "grade": grade})


def records_of(user):
    return RecordRepository.list_for_student(user.id)


# ----- access ---------------------------------------------------------------------

def test_records_require_login(client, data):
    response = client.get("/records")
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_admin_gets_403(admin_client, data):
    assert admin_client.get("/records").status_code == 403


def test_another_students_record_returns_403(student_client, data):
    CompletedCourseRecord.create(data["other"].id, "ENGL 156", data["fall"].id, "A")
    [theirs] = records_of(data["other"])
    assert student_client.post(f"/records/{theirs.id}/edit",
                               data={"term_id": data["fall"].id, "grade": "F"}).status_code == 403
    assert student_client.post(f"/records/{theirs.id}/delete").status_code == 403
    assert student_client.post("/records/99999/delete").status_code == 403
    db.session.expire_all()
    [unchanged] = records_of(data["other"])
    assert unchanged.grade.grade_label == "A"


# ----- list -----------------------------------------------------------------------

def test_empty_state_and_form(student_client, data):
    response = student_client.get("/records")
    assert response.status_code == 200
    assert EMPTY_STATE in response.data
    assert b"Fall 2026" in response.data      # started term is offered
    assert b"Future Term" not in response.data  # a term that hasn't started is not
    assert b'<option value="B+"' in response.data


def test_navbar_links_to_records(student_client, data):
    assert b'href="/records"' in student_client.get("/courses/").data


# ----- add ------------------------------------------------------------------------

def test_add_record_shows_it_in_the_table(student_client, data):
    response = add(student_client, "engl156", data["fall"].id, "B+")
    assert response.status_code == 302
    page = student_client.get("/records").data
    assert b"Completed course added." in page
    assert b"ENGL 156" in page and b"Fall 2026" in page and b"B+" in page
    assert EMPTY_STATE not in page


def test_add_without_grade_shows_dash(student_client, data):
    add(student_client, "ENGL 156", data["fall"].id)
    assert "—".encode() in student_client.get("/records").data


def test_add_refused_shows_every_reason_and_keeps_input(student_client, data):
    response = add(student_client, "XYZ 999", data["future"].id, "Z")
    assert response.status_code == 400
    page = response.data.decode()
    assert "Course XYZ 999 was not found in the catalog." in page
    assert "Future Term has not started yet" in page
    assert "Grade &#39;Z&#39; is not on the grading scale." in page
    assert 'value="XYZ 999"' in page
    assert records_of(data["student"]) == []


def test_add_duplicate_refused(student_client, data):
    add(student_client, "ENGL 156", data["fall"].id, "A")
    response = add(student_client, "ENGL 156", data["fall"].id, "B")
    assert response.status_code == 400
    assert b"You already have a record for ENGL 156 in Fall 2026." in response.data
    assert len(records_of(data["student"])) == 1


# ----- edit and delete -------------------------------------------------------------

def test_edit_record(student_client, data):
    add(student_client, "ENGL 156", data["fall"].id, "C")
    [record] = records_of(data["student"])
    response = student_client.post(f"/records/{record.id}/edit",
                                   data={"term_id": data["fall"].id, "grade": "A-"},
                                   follow_redirects=True)
    assert b"Record updated." in response.data
    db.session.expire_all()
    assert record.grade.grade_label == "A-"


def test_edit_refused_flashes_reason_and_keeps_record(student_client, data):
    add(student_client, "ENGL 156", data["fall"].id, "C")
    [record] = records_of(data["student"])
    response = student_client.post(f"/records/{record.id}/edit",
                                   data={"term_id": data["future"].id, "grade": "C"},
                                   follow_redirects=True)
    assert b"Future Term has not started yet" in response.data
    db.session.expire_all()
    assert record.term.name == "Fall 2026"


def test_delete_record(student_client, data):
    add(student_client, "ENGL 156", data["fall"].id, "A")
    [record] = records_of(data["student"])
    response = student_client.post(f"/records/{record.id}/delete", follow_redirects=True)
    assert b"Record deleted." in response.data
    assert EMPTY_STATE in response.data
    assert records_of(data["student"]) == []

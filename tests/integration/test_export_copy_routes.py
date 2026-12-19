"""FR-22 Export and FR-25 Copy through PlanController (bonus)."""
from datetime import time

import pytest

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, ScheduleSession, SemesterPlan, Student
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(code, section="01"):
    return (CourseSection.query.join(CourseSection.course)
            .filter(Course.code == code, CourseSection.section_code == section).one())


@pytest.fixture
def plan(app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    _, plan = SemesterPlan.create(student.id, fall.id)
    assert plan.add_section(seeded("ENGL 156"), []).ok
    return plan


@pytest.fixture
def spring(app):
    spring = AcademicTerm.query.filter_by(name="Spring 2027").one()
    s = CourseSection(course=Course.query.filter_by(code="ENGL 156").one(), term=spring,
                      section_code="01", instructor="Test", capacity=10)
    s.sessions.append(ScheduleSession(session_type="Lecture", day_of_week="Mon",
                                      start_time=time(9), end_time=time(11), room="R 2"))
    db.session.add(s)
    db.session.commit()
    return spring


def test_csv_download(student_client, plan):
    response = student_client.get(f"/plans/{plan.id}/export.csv")
    assert response.status_code == 200 and response.mimetype == "text/csv"
    assert 'attachment; filename="plan-fall-2026.csv"' == response.headers["Content-Disposition"]
    assert b"ENGL 156,English 1,01,Lecture,Sun,09:00,11:00" in response.data


def test_calendar_download(student_client, plan):
    response = student_client.get(f"/plans/{plan.id}/export.ics")
    assert response.mimetype == "text/calendar"
    assert response.data.count(b"BEGIN:VEVENT") == 1


def test_empty_plan_gives_no_file(student_client, app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    spring = AcademicTerm.query.filter_by(name="Spring 2027").one()
    _, empty = SemesterPlan.create(student.id, spring.id)
    response = student_client.get(f"/plans/{empty.id}/export.ics", follow_redirects=True)
    assert response.mimetype == "text/html" and b"Add courses before exporting." in response.data


def test_summary_has_export_buttons(student_client, plan):
    page = student_client.get(f"/plans/{plan.id}/summary").data.decode()
    assert f"/plans/{plan.id}/export.csv" in page and f"/plans/{plan.id}/export.ics" in page


def test_copy_page_and_copy(student_client, plan, spring):
    assert b"Copy plan to another term" in student_client.get(f"/plans/{plan.id}/copy").data
    response = student_client.post(f"/plans/{plan.id}/copy", data={"term_id": spring.id}, follow_redirects=True)
    assert b"Copied 1 section to Spring 2027." in response.data
    copied = SemesterPlan.find_for(plan.student_id, spring.id)
    assert [s.section_code for s in copied.sections] == ["01"]


def test_copy_refused_when_target_plan_exists(student_client, plan, spring):
    SemesterPlan.create(plan.student_id, spring.id)
    response = student_client.post(f"/plans/{plan.id}/copy", data={"term_id": spring.id})
    assert response.status_code == 400
    assert b"You already have a plan for Spring 2027." in response.data and b"Open the Spring 2027 plan" in response.data


def test_other_students_cannot_export_or_copy(app, plan):
    other = Student(university_id="202499996", full_name="Other", email="other4@zewailcity.edu.eg")
    other.set_password("Other@2026")
    db.session.add(other)
    db.session.commit()
    client = app.test_client()
    client.post("/login", data={"email": "other4@zewailcity.edu.eg", "password": "Other@2026"})
    for url in (f"/plans/{plan.id}/export.csv", f"/plans/{plan.id}/export.ics", f"/plans/{plan.id}/copy"):
        assert client.get(url).status_code == 403

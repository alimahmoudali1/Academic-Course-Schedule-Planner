"""NFR-04 forced-error tests: when the database fails during a save, the user sees the
model's "Save failed" message and the stored data is exactly as before.

Each test makes db.session.commit raise SQLAlchemyError (the team's usual way), sends
the real request through the route, then checks the database after the failure.
FR-12 change section gets the same test once that route is on main.
"""
import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import AcademicTerm, Course, CourseSection, SemesterPlan


def broken_commit():
    raise SQLAlchemyError("database is down")


def seeded_section(course_code, section_code="01"):
    return (
        CourseSection.query.join(CourseSection.course)
        .filter(Course.code == course_code, CourseSection.section_code == section_code)
        .one()
    )


def stored_section(section_id):
    """What the database holds for a section, read fresh (not from the session cache)."""
    db.session.expire_all()
    section = db.session.get(CourseSection, section_id)
    return (
        section.section_code, section.instructor, section.capacity,
        [(s.session_type, s.day_of_week, s.start_time, s.end_time, s.room)
         for s in section.ordered_sessions],
    )


@pytest.fixture
def fall(app):
    return AcademicTerm.query.filter_by(name="Fall 2026").one()


# ----- FR-05 add section (student) ------------------------------------------------------

def test_add_section_save_failure_keeps_the_plan(student_client, fall, monkeypatch):
    response = student_client.post("/plans", data={"term_id": fall.id})
    plan_id = int(response.headers["Location"].rstrip("/").split("/")[-1])
    engl, sch = seeded_section("ENGL 156"), seeded_section("SCH 210")
    student_client.post(f"/plans/{plan_id}/sections", data={"section_id": engl.id})

    monkeypatch.setattr(db.session, "commit", broken_commit)
    page = student_client.post(f"/plans/{plan_id}/sections", data={"section_id": sch.id},
                               follow_redirects=True).get_data(as_text=True)
    monkeypatch.undo()

    assert "Save failed. Your plan was not changed." in page
    db.session.expire_all()
    plan = db.session.get(SemesterPlan, plan_id)
    assert [s.id for s in plan.sections] == [engl.id]  # only the section added before


# ----- FR-17 admin section save -----------------------------------------------------------

def test_admin_section_create_failure_saves_nothing(admin_client, fall, monkeypatch):
    before = CourseSection.query.count()
    sch = Course.find_by_code("SCH 210")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    response = admin_client.post("/admin/sections/new", data={
        "course_id": sch.id, "term_id": fall.id, "section_code": "07",
        "instructor": "Dr. Test", "capacity": "20",
        "session_type": ["Lecture"], "session_day": ["Sun"],
        "session_start": ["14:00"], "session_end": ["16:00"], "session_room": ["R 9"],
    })
    monkeypatch.undo()

    assert response.status_code == 400
    assert "Save failed. Nothing was changed." in response.get_data(as_text=True)
    db.session.expire_all()
    assert CourseSection.query.count() == before


def test_admin_section_edit_failure_keeps_the_section(admin_client, monkeypatch):
    section_id = seeded_section("ENGL 156").id
    before = stored_section(section_id)

    monkeypatch.setattr(db.session, "commit", broken_commit)
    response = admin_client.post(f"/admin/sections/{section_id}/edit", data={
        "section_code": "09", "instructor": "Dr. New", "capacity": "99",
        "session_type": ["Lab"], "session_day": ["Mon"],
        "session_start": ["09:00"], "session_end": ["11:00"], "session_room": ["R 5"],
    })
    monkeypatch.undo()

    assert response.status_code == 400
    assert "Save failed. Nothing was changed." in response.get_data(as_text=True)
    assert stored_section(section_id) == before  # code, instructor, capacity and sessions

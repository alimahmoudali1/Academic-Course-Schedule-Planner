"""Integration tests for FR-01, FR-02 and FR-03: requests go through the routes and the database."""
from src.app.extensions import db
from src.app.models import Course


# ----- FR-01: Browse Available Courses ---------------------------------------

def test_catalog_lists_courses(student_client):
    response = student_client.get("/courses/")
    assert response.status_code == 200
    assert b"CSAI 103" in response.data  # first course by code
    assert b"Computer Organization and Architecture" in response.data


def test_catalog_shows_empty_message(app, student_client):
    for course in Course.query.all():
        db.session.delete(course)
    db.session.commit()
    response = student_client.get("/courses/")
    assert b"No courses yet" in response.data


def test_catalog_is_paginated(app, student_client):
    per_page = app.config["COURSES_PER_PAGE"]
    pages = -(-Course.query.count() // per_page)  # ceiling division
    page2 = student_client.get("/courses/?page=2")
    assert page2.status_code == 200
    assert f"Page 2 of {pages}".encode() in page2.data


# ----- FR-02: Search and Filter Courses --------------------------------------

def test_search_no_matches_message(student_client):
    response = student_client.get("/courses/?q=astrophysics")
    assert b"No courses match your search" in response.data
    assert b"Clear filters" in response.data


def test_invalid_credit_filter_is_rejected(student_client):
    response = student_client.get("/courses/?credits=abc")
    assert response.status_code == 200
    assert b"Credit hours must be a whole number" in response.data


def test_unknown_department_and_credits_are_ignored(student_client):
    total = Course.query.count()
    for url, warning in (
        ("/courses/?department=XYZ", b"Unknown department"),
        ("/courses/?credits=7", b"No courses have 7 credit hours"),
    ):
        response = student_client.get(url)
        assert response.status_code == 200
        assert warning in response.data
        assert f"{total} courses found".encode() in response.data  # list stays unfiltered


# ----- FR-03: View Course Details ---------------------------------------------

def test_course_details_show_prerequisites_and_sections(app, student_client):
    course = Course.query.filter_by(code="CSAI 204").one()
    response = student_client.get(f"/courses/{course.id}")
    assert response.status_code == 200
    assert b"CSAI 201" in response.data and b"CSAI 103" in response.data  # prerequisites
    assert b"Dr. Youssef Kamal" in response.data  # section
    assert b"Wed 09:00" in response.data  # schedule


def test_course_with_no_prerequisites(app, student_client):
    course = Course.query.filter_by(code="CSAI 111").one()
    response = student_client.get(f"/courses/{course.id}")
    assert b"No prerequisites" in response.data  # FR-14 wording for students


def test_missing_course_redirects_with_error(student_client):
    response = student_client.get("/courses/9999", follow_redirects=True)
    assert response.status_code == 200
    assert b"Course not found" in response.data
    assert b"Course Catalog" in response.data

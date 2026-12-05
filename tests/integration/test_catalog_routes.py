"""Integration tests for FR-01, FR-02 and FR-03: requests go through the routes and the database."""
from src.app.extensions import db
from src.app.models import Course


# ----- FR-01: Browse Available Courses ---------------------------------------

def test_catalog_lists_courses(client):
    response = client.get("/courses/")
    assert response.status_code == 200
    assert b"CSAI 103" in response.data  # first course by code
    assert b"Computer Organization and Architecture" in response.data


def test_catalog_shows_empty_message(app, client):
    for course in Course.query.all():
        db.session.delete(course)
    db.session.commit()
    response = client.get("/courses/")
    assert b"The course catalog is empty" in response.data


def test_catalog_is_paginated(app, client):
    per_page = app.config["COURSES_PER_PAGE"]
    pages = -(-Course.query.count() // per_page)  # ceiling division
    page2 = client.get("/courses/?page=2")
    assert page2.status_code == 200
    assert f"Page 2 of {pages}".encode() in page2.data


# ----- FR-02: Search and Filter Courses --------------------------------------

def test_search_no_matches_message(client):
    response = client.get("/courses/?q=astrophysics")
    assert b"No courses match your search" in response.data


def test_invalid_credit_filter_is_rejected(client):
    response = client.get("/courses/?credits=abc")
    assert response.status_code == 200
    assert b"Credit hours must be a whole number" in response.data


# ----- FR-03: View Course Details ---------------------------------------------

def test_course_details_show_prerequisites_and_sections(app, client):
    course = Course.query.filter_by(code="CSAI 204").one()
    response = client.get(f"/courses/{course.id}")
    assert response.status_code == 200
    assert b"CSAI 201" in response.data and b"CSAI 103" in response.data  # prerequisites
    assert b"Dr. Youssef Kamal" in response.data  # section
    assert b"Wed 09:00" in response.data  # schedule


def test_course_with_no_prerequisites(app, client):
    course = Course.query.filter_by(code="CSAI 111").one()
    response = client.get(f"/courses/{course.id}")
    assert b"None required." in response.data


def test_missing_course_redirects_with_error(client):
    response = client.get("/courses/9999", follow_redirects=True)
    assert response.status_code == 200
    assert b"That course was not found" in response.data
    assert b"Course Catalog" in response.data

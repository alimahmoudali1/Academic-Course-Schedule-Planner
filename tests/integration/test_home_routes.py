"""GET / (main.index): every branch, for a visitor, a student and an administrator."""
from sqlalchemy.exc import SQLAlchemyError

from src.app.models import Course


def test_visitor_sees_the_home_page_with_log_in(client):
    response = client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'href="/login"' in page and "Log in to start" in page
    assert f"{Course.count()} courses in the catalog" in page


def test_student_sees_browse_courses(student_client):
    response = student_client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Browse courses" in page and 'href="/courses/"' in page
    assert "Log in to start" not in page


def test_admin_sees_the_home_page_too(admin_client):
    response = admin_client.get("/")
    assert response.status_code == 200
    assert "Browse courses" in response.get_data(as_text=True)


def test_database_error_still_shows_the_page(client, monkeypatch):
    def broken():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(Course, "count", broken)
    response = client.get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "courses in the catalog" not in page  # count and term are hidden, page still works

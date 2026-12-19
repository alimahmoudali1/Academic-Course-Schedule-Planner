"""Integration tests for UC-21 Log In and NFR-03 (login, logout, role checks, CSRF)."""
from flask import session

from src.app import create_app
from src.app.controllers.auth.auth_controller import require_role
from src.app.extensions import db
from src.app.models import ADMIN
from src.app.seed import seed_database
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, STUDENT_EMAIL, STUDENT_PASSWORD, log_in


def test_login_page_loads(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Sign in" in response.data


def test_catalog_requires_login(client):
    response = client.get("/courses/?q=csai")
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_wrong_password_and_unknown_email_get_the_same_error(client):
    wrong = log_in(client, STUDENT_EMAIL, "wrong-password")
    unknown = log_in(client, "nobody@zewailcity.edu.eg", "whatever")
    for response in (wrong, unknown):
        assert response.status_code == 401
        assert b"Incorrect email or password." in response.data
    assert client.get("/courses/").status_code == 302  # still not logged in


def test_student_login_opens_the_dashboard(client):
    with client:
        response = log_in(client, STUDENT_EMAIL, STUDENT_PASSWORD)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/dashboard")  # FR-24
        assert session["role"] == "STUDENT"
    assert client.get("/courses/").status_code == 200


def test_login_returns_to_the_requested_page(client):
    response = log_in(client, STUDENT_EMAIL, STUDENT_PASSWORD, next="/courses/?q=csai")
    assert response.headers["Location"] == "/courses/?q=csai"


def test_login_ignores_external_next(client):
    response = log_in(client, STUDENT_EMAIL, STUDENT_PASSWORD, next="https://evil.example/")
    assert response.headers["Location"].endswith("/dashboard")


def test_logout_ends_the_session(student_client):
    assert student_client.get("/courses/").status_code == 200
    response = student_client.post("/logout")
    assert response.headers["Location"].endswith("/login")
    assert student_client.get("/courses/").status_code == 302


def test_student_gets_403_on_admin_route(app):
    @require_role(ADMIN)
    def admin_only():
        return "admin page"

    # Register the route before the app handles any request.
    app.add_url_rule("/test-admin-only", "test_admin_only", admin_only)
    student, admin = app.test_client(), app.test_client()
    log_in(student, STUDENT_EMAIL, STUDENT_PASSWORD)
    log_in(admin, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert student.get("/test-admin-only").status_code == 403
    assert admin.get("/test-admin-only").status_code == 200


def test_login_form_needs_csrf_token():
    app = create_app("testing")
    app.config["WTF_CSRF_ENABLED"] = True
    with app.app_context():
        seed_database()
        response = log_in(app.test_client(), ADMIN_EMAIL, ADMIN_PASSWORD)
        assert response.status_code == 400
        db.session.remove()
        db.drop_all()
        db.engine.dispose()

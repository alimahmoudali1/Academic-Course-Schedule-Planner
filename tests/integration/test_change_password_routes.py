"""FR-21 Change password through the route GET/POST /account/password (bonus 2)."""
import logging

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from tests.conftest import (
    ADMIN_EMAIL, ADMIN_PASSWORD, STUDENT_EMAIL, STUDENT_PASSWORD, log_in,
)

URL = "/account/password"
NEW = "NewPass@2026"


def change(client, current, new, confirm=None, **kwargs):
    return client.post(URL, data={
        "current_password": current, "new_password": new,
        "confirm_password": new if confirm is None else confirm,
    }, **kwargs)


def can_log_in(app, email, password):
    return log_in(app.test_client(), email, password).status_code == 302


def test_page_needs_login(client):
    response = client.get(URL)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize("who", ["student_client", "admin_client"])
def test_page_and_top_bar_link_for_students_and_admins(request, who):
    client = request.getfixturevalue(who)
    page = client.get(URL).get_data(as_text=True)
    assert "<h1>Change password</h1>" in page
    for name in ("current_password", "new_password", "confirm_password", "csrf_token"):
        assert f'name="{name}"' in page
    home = client.get("/plans/new" if who == "student_client" else "/admin/courses").get_data(as_text=True)
    assert f'href="{URL}"' in home


def test_change_keeps_the_user_logged_in_and_swaps_the_password(app, student_client):
    page = change(student_client, STUDENT_PASSWORD, NEW, follow_redirects=True).get_data(as_text=True)
    assert "Password changed." in page
    assert student_client.get("/plans/new").status_code == 200  # still logged in
    assert can_log_in(app, STUDENT_EMAIL, NEW)
    assert not can_log_in(app, STUDENT_EMAIL, STUDENT_PASSWORD)


def test_admin_can_change_their_password(app, admin_client):
    assert change(admin_client, ADMIN_PASSWORD, NEW).status_code == 302
    assert can_log_in(app, ADMIN_EMAIL, NEW)


@pytest.mark.parametrize("current, new, confirm, message", [
    ("wrong", NEW, NEW, "Current password is incorrect."),
    (STUDENT_PASSWORD, "", "", "Please enter a new password."),
    (STUDENT_PASSWORD, "x" * 73, "x" * 73, "New password must be 72 bytes or fewer."),
    (STUDENT_PASSWORD, NEW, "Other@2026", "New passwords do not match."),
    (STUDENT_PASSWORD, STUDENT_PASSWORD, STUDENT_PASSWORD,
     "New password must be different from the current one."),
])
def test_refused_change_shows_the_reason_and_keeps_the_password(
        app, student_client, current, new, confirm, message):
    response = change(student_client, current, new, confirm)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert can_log_in(app, STUDENT_EMAIL, STUDENT_PASSWORD)


def test_save_failure_shows_the_message_and_keeps_the_password(app, student_client, monkeypatch):
    def broken_commit():
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "commit", broken_commit)
    response = change(student_client, STUDENT_PASSWORD, NEW)
    monkeypatch.undo()

    assert response.status_code == 400
    assert "Save failed. Your password was not changed." in response.get_data(as_text=True)
    assert can_log_in(app, STUDENT_EMAIL, STUDENT_PASSWORD)


def test_form_needs_csrf_token(app, student_client):
    app.config["WTF_CSRF_ENABLED"] = True  # the testing config turns it off; this test turns it back on
    assert change(student_client, STUDENT_PASSWORD, NEW).status_code == 400
    app.config["WTF_CSRF_ENABLED"] = False
    assert can_log_in(app, STUDENT_EMAIL, STUDENT_PASSWORD)


def test_passwords_are_never_logged(student_client, caplog):
    caplog.set_level(logging.DEBUG)
    change(student_client, "wrong-Guess@1", NEW)
    change(student_client, STUDENT_PASSWORD, NEW)
    for secret in ("wrong-Guess@1", STUDENT_PASSWORD, NEW):
        assert secret not in caplog.text

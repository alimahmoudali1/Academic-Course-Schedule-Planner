
"""Integration tests for FR-04, FR-05 and FR-11."""

import pytest

from src.app import create_app
from src.app.extensions import db


@pytest.fixture
def app():
    app = create_app("testing")
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
    )

    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def test_plans_blueprint_is_registered(app):
    """The plans blueprint should be registered."""
    assert "plans" in app.blueprints


def test_new_plan_route_exists(app):
    """The create-plan page should have a registered route."""
    rules = [
        rule.rule
        for rule in app.url_map.iter_rules()
    ]

    assert "/plans/new" in rules


def test_create_plan_route_exists(app):
    """The create-plan POST route should be registered."""
    rules = [
        rule
        for rule in app.url_map.iter_rules()
        if "POST" in rule.methods
    ]

    assert "/" in [
        rule.rule
        for rule in app.url_map.iter_rules()
        if "POST" in rule.methods
    ]
    assert "/plans/" in rules


def test_plan_detail_route_exists(app):
    """The plan detail route should be registered."""
    rules = [
        rule.rule
        for rule in app.url_map.iter_rules()
    ]

    assert "/plans/<int:plan_id>" in rules


def test_add_section_route_exists(app):
    """The add-section route should be registered."""
    rules = [
        rule.rule
        for rule in app.url_map.iter_rules()
    ]

    assert "/plans/<int:plan_id>/sections" in rules


def test_remove_section_route_exists(app):
    """The remove-section route should be registered."""
    rules = [
        rule.rule
        for rule in app.url_map.iter_rules()
    ]

    assert (
        "/plans/<int:plan_id>/sections/"
        "<int:section_id>/delete"
    ) in rules

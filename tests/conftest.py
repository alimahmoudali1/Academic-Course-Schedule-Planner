import pytest

from src.app import create_app
from src.app.extensions import db
from src.app.seed import seed_database

STUDENT_EMAIL = "student@zewailcity.edu.eg"
STUDENT_PASSWORD = "Student@2026"
ADMIN_EMAIL = "admin@zewailcity.edu.eg"
ADMIN_PASSWORD = "Admin@2026"


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        seed_database()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # close pooled connections (no ResourceWarnings)


@pytest.fixture
def client(app):
    """A visitor who is not logged in."""
    return app.test_client()


def log_in(client, email, password, **extra):
    return client.post("/login", data={"email": email, "password": password, **extra})


@pytest.fixture
def student_client(app):
    """A client logged in as the demo student."""
    client = app.test_client()
    log_in(client, STUDENT_EMAIL, STUDENT_PASSWORD)
    return client


@pytest.fixture
def admin_client(app):
    """A client logged in as the demo administrator."""
    client = app.test_client()
    log_in(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    return client

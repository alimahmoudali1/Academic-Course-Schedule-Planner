import pytest

from src.app import create_app
from src.app.extensions import db
from src.app.seed import seed_database


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        seed_database()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()

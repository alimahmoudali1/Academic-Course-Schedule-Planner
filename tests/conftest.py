import pytest

from src import create_app
from src.extensions import db
from src.seed import seed_database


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

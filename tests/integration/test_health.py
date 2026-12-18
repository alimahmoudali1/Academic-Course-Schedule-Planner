"""NFR-04: GET /health, used by Docker's HEALTHCHECK and the uptime monitor."""
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db


def test_health_is_ok_without_logging_in(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_health_is_503_when_the_database_is_down(client, monkeypatch):
    def broken_execute(*args, **kwargs):
        raise SQLAlchemyError("database is down")

    monkeypatch.setattr(db.session, "execute", broken_execute)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.get_json() == {"status": "unavailable"}

    monkeypatch.undo()  # the database is back: the next check is ok again
    assert client.get("/health").status_code == 200

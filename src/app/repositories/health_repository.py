"""HealthRepository: the database check behind GET /health (NFR-04).

Even a trivial query belongs in the repository layer, so the controller only
asks "is the database up?" and never runs SQL itself.
"""
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.repositories.base_repository import BaseRepository


class HealthRepository(BaseRepository):

    @staticmethod
    def database_is_up():
        """True if the database answers a trivial query, False on any database error."""
        try:
            db.session.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            db.session.rollback()  # leave the session usable for the next request
            return False

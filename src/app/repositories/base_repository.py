"""BaseRepository: the one place that owns the database transaction (bonus 1C).

Every save in the app goes through add(), save() or delete(): they commit,
and on a database error they roll back and return a refused ValidationResult,
so the rows already stored stay as they were.

The failure message is a parameter, so each model keeps its own text, e.g.
    "Save failed. Your records were not changed."   (records)
    "Save failed. Nothing was changed."              (courses, sections)
    "Save failed. Your plan was not changed."        (plans)
"""
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.results import ValidationResult


class BaseRepository:
    """Shared transaction handling; each feature's repository inherits from it."""

    @staticmethod
    def save(message, change=None):
        """Run change() (if any), then commit.

        change is a function that edits the session, e.g. sets new values on an
        object. It runs inside the try, so a failure while applying it is
        rolled back too. Returns ValidationResult(True), or
        ValidationResult(False, [message]) after a rollback.
        """
        try:
            if change is not None:
                change()
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            return ValidationResult(False, [message])
        return ValidationResult(True)

    @classmethod
    def add(cls, obj, message):
        """Insert a new object and commit."""
        return cls.save(message, lambda: db.session.add(obj))

    @classmethod
    def delete(cls, obj, message):
        """Delete an object and commit."""
        return cls.save(message, lambda: db.session.delete(obj))

    @staticmethod
    def stage_add(obj):
        """Put a new object in the session without committing (use inside a save() change)."""
        db.session.add(obj)

    @staticmethod
    def stage_delete(obj):
        """Mark an object for deletion without committing (use inside a save() change)."""
        db.session.delete(obj)

    @staticmethod
    def rollback():
        """After a failed read, leave the session usable (error pages, /health)."""
        db.session.rollback()

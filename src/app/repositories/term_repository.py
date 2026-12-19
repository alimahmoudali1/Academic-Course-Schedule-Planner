"""TermRepository: academic-term queries (bonus 1C)."""
from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.repositories.base_repository import BaseRepository


class TermRepository(BaseRepository):

    @staticmethod
    def find(term_id):
        """The term with this id, or None (also for an empty or missing id)."""
        return db.session.get(AcademicTerm, term_id) if term_id not in (None, "") else None

    @staticmethod
    def get_active():
        """The term marked as active, or the latest one if none is marked."""
        return (
            AcademicTerm.query.filter_by(is_active=True).first()
            or AcademicTerm.query.order_by(AcademicTerm.start_date.desc()).first()
        )

    @staticmethod
    def list_all():
        """Every term, newest first."""
        return AcademicTerm.query.order_by(AcademicTerm.start_date.desc()).all()

    @staticmethod
    def list_by_start():
        """Every term, oldest first (the plan term picker filters these)."""
        return AcademicTerm.query.order_by(AcademicTerm.start_date).all()

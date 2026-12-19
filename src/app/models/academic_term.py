"""AcademicTerm model (for example "Fall 2026"), Design v1.1."""
from datetime import date

from src.app.extensions import db


class AcademicTerm(db.Model):
    __tablename__ = "academic_terms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, default=False, nullable=False)

    sections = db.relationship("CourseSection", back_populates="term")

    def __repr__(self):
        return f"<AcademicTerm {self.name}>"

    def has_ended(self, today=None):
        """True once the term's end date has passed (used by FR-04 and FR-15)."""
        return (today or date.today()) > self.end_date

    def has_started(self, today=None):
        """True once the term's start date has arrived (used by FR-04 and FR-13)."""
        return (today or date.today()) >= self.start_date

    @classmethod
    def get_active(cls):
        """The term marked as active, or the latest one if none is marked."""
        from src.app.repositories.term_repository import TermRepository  # bonus 1C; no circular import

        return TermRepository.get_active()

    @classmethod
    def list_all(cls):
        """Every term, newest first (term pickers on the admin pages, FR-17)."""
        from src.app.repositories.term_repository import TermRepository

        return TermRepository.list_all()

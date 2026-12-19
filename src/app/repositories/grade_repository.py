"""GradeRepository: database work for the grading scale (FR-13, FR-06, FR-10).

The scale itself (GRADING_SCALE, SRS v1.1 Appendix A) and the label rule
(GradeScale.normalize) stay in the model; this class only reads and writes rows.
"""
from decimal import Decimal

from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.grade_scale import GRADING_SCALE, GradeScale
from src.app.repositories.base_repository import BaseRepository


class GradeRepository(BaseRepository):

    @staticmethod
    def find(label):
        """The grade with this label (case and spaces ignored), or None if unknown or blank."""
        label = GradeScale.normalize(label)
        if label is None:
            return None
        return GradeScale.query.filter_by(grade_label=label).first()

    @staticmethod
    def get(grade_id):
        """The grade with this id, or None (FR-23 edit and delete)."""
        return db.session.get(GradeScale, grade_id) if grade_id else None

    @staticmethod
    def all():
        """Every grade, best first (A ... F), pass/fail grades last; fills the grade drop-down."""
        return GradeScale.query.order_by(
            GradeScale.is_pass_fail, GradeScale.grade_points.desc(), GradeScale.grade_label
        ).all()

    @staticmethod
    def seed():
        """Insert the Appendix A grades that are not in the table yet.

        Safe to run more than once: existing labels are left as they are,
        so an edited grade is never overwritten. Called from seed_database().
        A database error is rolled back and raised, because seeding must not
        half-succeed silently.
        """
        existing = {grade.grade_label for grade in GradeScale.query.all()}
        for label, points, is_pass_fail in GRADING_SCALE:
            if label not in existing:
                db.session.add(
                    GradeScale(
                        grade_label=label,
                        grade_points=Decimal(points),
                        is_pass_fail=is_pass_fail,
                    )
                )
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise

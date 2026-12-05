"""GradeScale model: the project's grading scale (SRS v1.1, Appendix A).

Used by FR-13 (a completed record's optional grade must exist here),
FR-06 (an F record does not meet a prerequisite) and FR-10 (GPA points).
"""
from decimal import Decimal

from sqlalchemy import false
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db

# SRS v1.1, Appendix A: (grade_label, grade_points, is_pass_fail).
# Points are strings so Decimal keeps them exact (3.3, not 3.2999...).
GRADING_SCALE = [
    ("A", "4.00", False),
    ("A-", "3.70", False),
    ("B+", "3.30", False),
    ("B", "3.00", False),
    ("B-", "2.70", False),
    ("C+", "2.30", False),
    ("C", "2.00", False),
    ("C-", "1.70", False),
    ("D+", "1.30", False),
    ("D", "1.00", False),
    ("F", "0.00", False),
    ("P", "0.00", True),  # pass/fail: counts as completed, skipped by GPA
]


class GradeScale(db.Model):
    __tablename__ = "grading_scale"

    id = db.Column(db.Integer, primary_key=True)
    grade_label = db.Column(db.String(5), unique=True, nullable=False)
    grade_points = db.Column(db.Numeric(3, 2), nullable=False)
    is_pass_fail = db.Column(db.Boolean, nullable=False, default=False, server_default=false())

    def __repr__(self):
        return f"<GradeScale {self.grade_label}>"

    @staticmethod
    def normalize(label):
        """" b+ " -> "B+"; None or blank -> None (no grade entered)."""
        if label is None:
            return None
        label = str(label).strip().upper()
        return label or None

    @classmethod
    def find(cls, label):
        """The grade with this label (case and spaces ignored), or None if unknown."""
        label = cls.normalize(label)
        if label is None:
            return None
        return cls.query.filter_by(grade_label=label).first()

    @classmethod
    def all(cls):
        """Every grade, best first (A ... F), pass/fail grades last; fills the grade drop-down."""
        return cls.query.order_by(
            cls.is_pass_fail, cls.grade_points.desc(), cls.grade_label
        ).all()


def seed_grading_scale():
    """Insert the Appendix A grades that are not in the table yet.

    Safe to run more than once: existing labels are left as they are,
    so an edited grade is never overwritten. Called from seed_database().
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

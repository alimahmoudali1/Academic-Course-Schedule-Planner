"""GradeScale model: the project's grading scale (SRS v1.1, Appendix A).

Used by FR-13 (a completed record's optional grade must exist here),
FR-06 (an F record does not meet a prerequisite) and FR-10 (GPA points).
Queries and the seed are in GradeRepository (src/app/repositories/grade_repository.py).
"""
from sqlalchemy import false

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

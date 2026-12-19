"""GradeScale model: the project's grading scale (SRS v1.1, Appendix A).

Used by FR-13 (a completed record's optional grade must exist here),
FR-06 (an F record does not meet a prerequisite) and FR-10 (GPA points).
Bonus FR-23 (Ziad Massad): administrators edit the scale; the rules are at the end of the class.
Queries and the seed are in GradeRepository (src/app/repositories/grade_repository.py).
"""
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import false

from src.app.extensions import db
from src.app.models.results import ValidationResult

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

# FR-23 rules
FAILING_LABEL = "F"  # FR-06 treats F as "not completed", so it can't be removed or renamed
LABEL_PATTERN = re.compile(r"^[A-Z0-9+-]{1,5}$")
MIN_POINTS, MAX_POINTS = Decimal("0.00"), Decimal("4.00")
SAVE_FAILED = "Save failed. The grading scale was not changed."
LABEL_EXISTS = "Grade label already exists."
POINTS_RANGE = "Points must be between 0.00 and 4.00."
GRADE_IN_USE = "This grade is used by completed records and can't be removed."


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

    # ----- FR-23 Manage the grading scale (Ziad Massad) -----------------------

    @classmethod
    def validate(cls, label, points, is_pass_fail=False, grade_id=None):
        """Check one entry; returns (errors, clean label, Decimal points). grade_id skips itself."""
        from src.app.repositories.grade_repository import GradeRepository  # Team Rule 5: no circular import

        errors = []
        label = cls.normalize(label)
        if label is None:
            errors.append("Grade label is required.")
        elif not LABEL_PATTERN.match(label):
            errors.append("Grade label must be 1 to 5 letters, digits, + or -.")
        else:
            same = GradeRepository.find(label)
            if same is not None and same.id != grade_id:
                errors.append(LABEL_EXISTS)

        value = None
        try:
            value = Decimal(str(points).strip())
        except (InvalidOperation, ValueError):
            errors.append("Points must be a number, for example 3.30.")
        if value is not None:
            if not value.is_finite() or not MIN_POINTS <= value <= MAX_POINTS:
                errors.append(POINTS_RANGE)
                value = None
            elif value != value.quantize(Decimal("0.01")):
                errors.append("Points can have at most 2 decimals.")
                value = None
        return errors, label, (value.quantize(Decimal("0.01")) if value is not None else None)

    @classmethod
    def create(cls, label, points, is_pass_fail=False):
        from src.app.repositories.grade_repository import GradeRepository

        errors, label, value = cls.validate(label, points, is_pass_fail)
        if errors:
            return ValidationResult(False, errors)
        grade = cls(grade_label=label, grade_points=value, is_pass_fail=bool(is_pass_fail))
        return GradeRepository.add(grade, SAVE_FAILED)

    def is_used(self):
        """True if any completed-course record has this grade."""
        from src.app.repositories.record_repository import RecordRepository

        return RecordRepository.uses_grade(self.grade_label)

    def update(self, label, points, is_pass_fail=False):
        """Points and the pass/fail flag may change; a used grade or F keeps its label."""
        from src.app.repositories.grade_repository import GradeRepository

        errors, label, value = self.validate(label, points, is_pass_fail, grade_id=self.id)
        if label is not None and label != self.grade_label:
            if self.grade_label == FAILING_LABEL:
                errors.append("F can't be renamed: prerequisites use it as the failing grade.")
            elif self.is_used():
                errors.append("This grade is used by completed records and can't be renamed.")
        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.grade_label = label
            self.grade_points = value
            self.is_pass_fail = bool(is_pass_fail)

        return GradeRepository.save(SAVE_FAILED, apply)

    def can_delete(self):
        if self.grade_label == FAILING_LABEL:
            return ValidationResult(False, ["F can't be removed: prerequisites use it as the failing grade."])
        if self.is_used():
            return ValidationResult(False, [GRADE_IN_USE])
        return ValidationResult(True)

    def delete(self):
        from src.app.repositories.grade_repository import GradeRepository

        allowed = self.can_delete()
        if not allowed.ok:
            return allowed
        return GradeRepository.delete(self, SAVE_FAILED)

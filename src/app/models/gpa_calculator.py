"""FR-10 Calculate GPA, built with the Strategy pattern (bonus 1D).

GpaCalculator owns the GPA rule: GPA = sum(points x credits) / sum(credits),
rounded to 2 decimals with ROUND_HALF_UP. It never decides how many points a
grade is worth: it asks a GradingStrategy. ScaleGradingStrategy answers from the
grading_scale table (SRS v1.1, Appendix A), which the controller reads through
GradeRepository and passes in, so this module never queries the database.

Design v1.1 says calculate() returns a Decimal and raises InvalidGradeError.
It returns a GpaResult instead, because FR-10 must mark every invalid row, not
only the first one.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

NO_GRADED_ROWS = "Add at least one graded course"
FIX_ROWS = "Please correct the highlighted rows."
BAD_CREDITS = "Credits must be a whole number greater than 0."
BAD_GRADE = "Choose a grade from the grading scale."

TWO_PLACES = Decimal("0.01")


class GradingStrategy(ABC):
    """How a grade label turns into grade points. One subclass per grading system."""

    @abstractmethod
    def is_known(self, label):
        """True when the label exists in this grading system."""

    @abstractmethod
    def points_for(self, label):
        """Grade points as a Decimal, or None when the grade is not counted (pass/fail).

        Only called for labels where is_known(label) is True.
        """


class ScaleGradingStrategy(GradingStrategy):
    """Grade points from the grading_scale rows (GradeScale objects).

    `grades` is what GradeRepository.all() returns; anything with grade_label,
    grade_points and is_pass_fail works, so unit tests need no database.
    """

    def __init__(self, grades):
        self._grades = {g.grade_label.upper(): g for g in grades}

    @staticmethod
    def _key(label):
        return str(label).strip().upper() if label is not None else ""

    def is_known(self, label):
        return self._key(label) in self._grades

    def points_for(self, label):
        grade = self._grades[self._key(label)]
        if grade.is_pass_fail:
            return None
        return Decimal(str(grade.grade_points))


@dataclass
class GpaEntry:
    """One row of the calculator: a completed-course record or a what-if row."""

    credits: object             # int from a record; raw form text from a what-if row
    grade: object               # grade label, or None/"" when there is none
    label: str = ""             # what the page shows, e.g. "CSAI 111"
    from_record: bool = False   # True: a saved record; False: a what-if row (never saved)

    @classmethod
    def from_record(cls, record):
        """Build a row from a CompletedCourseRecord (FR-13)."""
        grade = record.grade.grade_label if record.grade is not None else None
        return cls(record.course.credits, grade, record.course.code, from_record=True)

    def is_blank(self):
        """A what-if row the student left empty: ignored, not an error."""
        return _blank(self.credits) and _blank(self.grade)


@dataclass
class GpaResult:
    """Outcome of GpaCalculator.calculate. gpa is None when there is no GPA to show."""

    gpa: object = None                                    # Decimal with 2 places, or None
    total_credits: int = 0                                # credits of counted rows only
    quality_points: Decimal = Decimal("0.00")             # sum(points x credits)
    errors_by_row: dict = field(default_factory=dict)     # row index -> list of messages
    points_by_row: dict = field(default_factory=dict)     # row index -> points x credits
    message: object = None                                # page-level message, or None

    @property
    def ok(self):
        return self.gpa is not None

    @property
    def unrounded_gpa(self):
        """quality points / credits before rounding (3.625), for the "How it is calculated" card."""
        if not self.ok:
            return None
        return (self.quality_points / self.total_credits).normalize()


class GpaCalculator:
    """FR-10: the GPA rule. The grading system is plugged in as a strategy."""

    def __init__(self, strategy):
        self.strategy = strategy

    def calculate(self, entries):
        """Check every row, then compute the GPA from the rows that count.

        Skipped without an error: record rows with no grade, pass/fail grades,
        and what-if rows left empty. Any invalid row means no GPA.
        """
        result = GpaResult()
        quality_points = Decimal("0")
        total_credits = 0

        for index, entry in enumerate(entries):
            if entry.is_blank() or (entry.from_record and _blank(entry.grade)):
                continue

            errors = []
            credits = _whole_credits(entry.credits)
            if credits is None:
                errors.append(BAD_CREDITS)
            if not self.strategy.is_known(entry.grade):
                errors.append(BAD_GRADE)
            if errors:
                result.errors_by_row[index] = errors
                continue

            points = self.strategy.points_for(entry.grade)
            if points is None:  # pass/fail: counts as completed, not in the GPA
                continue
            row_points = points * credits
            result.points_by_row[index] = row_points.quantize(TWO_PLACES)
            quality_points += row_points
            total_credits += credits

        if result.errors_by_row:
            result.message = FIX_ROWS
            return result
        if total_credits == 0:
            result.message = NO_GRADED_ROWS
            return result

        result.total_credits = total_credits
        result.quality_points = quality_points.quantize(TWO_PLACES)
        result.gpa = (quality_points / total_credits).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        return result


def _blank(value):
    return value is None or str(value).strip() == ""


def _whole_credits(value):
    """The credits as an int if they are a whole number > 0, otherwise None.

    Accepts 3 or "3"; refuses 0, -1, "2.5", "x", True and empty.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    text = str(value).strip() if value is not None else ""
    if not (text.isascii() and text.isdigit()):  # rejects "-1", "2.5", "x", "²" and ""
        return None
    number = int(text)
    return number if number > 0 else None

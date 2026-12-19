"""FR-06: validate course prerequisites against a student's completed records.

This is the only place that decides whether prerequisites are met (Design v1.1,
"one rule, one place"). It uses duck typing, so it works with the SQLAlchemy
models and with simple fake objects in unit tests:

    course.prerequisites   -> list of courses, each with a .code
    record.course          -> the completed course (with a .code)
    record.grade           -> None, a grade label such as "B+", or a GradeScale
                              object that has .grade_label
"""
from src.app.models.results import (
    MISSING,
    NONE_REQUIRED,
    SATISFIED,
    UNDETERMINED,
    PrereqProgress,
    PrereqResult,
)

FAILING_GRADE = "F"


def grade_counts_as_completed(grade):
    """True when a record with this grade meets a prerequisite.

    No grade entered counts, any passing grade (including pass/fail "P") counts;
    only F does not.
    """
    if grade is None:
        return True
    label = getattr(grade, "grade_label", grade)  # GradeScale object or plain label
    if label is None:
        return True
    return str(label).strip().upper() != FAILING_GRADE


class PrerequisiteChecker:
    @staticmethod
    def check(course, records):
        """Return a PrereqResult for `course` given the student's `records`."""
        prerequisites = list(course.prerequisites or [])

        # Rule 1: nothing required, so the student's records don't matter.
        if not prerequisites:
            return PrereqResult(NONE_REQUIRED)

        # Rule 2: no records at all, so we can't tell; never assume eligibility.
        records = list(records or [])
        if not records:
            return PrereqResult(UNDETERMINED)

        # Rule 3: a prerequisite is met by any record of that course that isn't F.
        completed_codes = {
            record.course.code
            for record in records
            if grade_counts_as_completed(record.grade)
        }

        # Rule 4: list every unmet prerequisite, in the course's own order.
        missing = [p for p in prerequisites if p.code not in completed_codes]
        if missing:
            return PrereqResult(MISSING, missing)
        return PrereqResult(SATISFIED)

    @staticmethod
    def progress(course, records):
        """FR-14: mark each prerequisite Met or Missing; the overall status comes from check().

        With no records the status is UNDETERMINED and every item is None (can't check yet).
        """
        result = PrerequisiteChecker.check(course, records)
        prerequisites = sorted(course.prerequisites or [], key=lambda p: p.code)
        if result.status == UNDETERMINED:
            return PrereqProgress(result.status, [(p, None) for p in prerequisites])
        missing = {p.code for p in result.missing}
        return PrereqProgress(result.status, [(p, p.code not in missing) for p in prerequisites])

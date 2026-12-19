"""CompletedCourseRecord model: a course the student says they finished (FR-13).

Records feed FR-06 (prerequisites), FR-10 (GPA) and FR-14 (progress).
Every FR-13 rule lives here; the controller only passes the form values in
and shows the ValidationResult errors. Queries and saves go through
RecordRepository and GradeRepository (src/app/repositories/).
"""
import re
from datetime import datetime, timezone

from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.models.course import Course
from src.app.models.grade_scale import GradeScale
from src.app.models.prerequisite_checker import grade_counts_as_completed
from src.app.models.results import ValidationResult

SAVE_FAILED = "Save failed. Your records were not changed."

# "csai203", "CSAI  203" or " csai 203 " -> "CSAI 203"
_CODE_PATTERN = re.compile(r"^([A-Z]+)\s*(\d+[A-Z]?)$")


def normalize_course_code(raw):
    code = " ".join((raw or "").upper().split())
    match = _CODE_PATTERN.match(code)
    return f"{match.group(1)} {match.group(2)}" if match else code


class CompletedCourseRecord(db.Model):
    __tablename__ = "completed_courses"
    __table_args__ = (
        db.UniqueConstraint(
            "student_id", "course_id", "term_id", name="uq_completed_student_course_term"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False
    )
    term_id = db.Column(
        db.Integer, db.ForeignKey("academic_terms.id", ondelete="RESTRICT"), nullable=False
    )
    grade_id = db.Column(  # optional: a record may have no grade yet
        db.Integer, db.ForeignKey("grading_scale.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    student = db.relationship("User")
    course = db.relationship("Course")
    term = db.relationship("AcademicTerm")
    grade = db.relationship("GradeScale")

    def __repr__(self):
        return f"<CompletedCourseRecord student={self.student_id} course={self.course_id}>"

    # ----- Rules --------------------------------------------------------------

    def counts_as_completed(self):
        """F is stored but does not meet a prerequisite (same rule as FR-06)."""
        return grade_counts_as_completed(self.grade)

    @staticmethod
    def _check_term(term_id, errors):
        """The term must exist and must have started; returns it or None."""
        if term_id in (None, ""):
            errors.append("Please choose a term.")
            return None
        from src.app.repositories.term_repository import TermRepository  # no circular import

        term = TermRepository.find(term_id)
        if term is None:
            errors.append("The selected term does not exist.")
            return None
        if not term.has_started():
            errors.append(f"{term.name} has not started yet, so it can't have a completed course.")
        return term

    @staticmethod
    def _check_grade(grade_label, errors):
        """An empty grade is allowed; any other label must be on the scale. Returns it or None."""
        # Imported here, not at the top, to avoid a circular import (the repository imports this model).
        from src.app.repositories.grade_repository import GradeRepository

        if GradeScale.normalize(grade_label) is None:
            return None
        grade = GradeRepository.find(grade_label)
        if grade is None:
            errors.append(f"Grade '{str(grade_label).strip()}' is not on the grading scale.")
        return grade

    # ----- Changes (each returns a ValidationResult) --------------------------

    @classmethod
    def create(cls, student_id, course_code, term_id, grade_label=None):
        """FR-13 add: validate everything, report every reason, save only if all pass."""
        # Imported here, not at the top, to avoid a circular import (the repository imports this model).
        from src.app.repositories.record_repository import RecordRepository

        errors = []

        code = normalize_course_code(course_code)
        course = None
        if not code:
            errors.append("Please enter a course code.")
        else:
            # Repository migration per owner: Course's owner moves this lookup.
            course = Course.find_by_code(code)
            if course is None:
                errors.append(f"Course {code} was not found in the catalog.")

        term = cls._check_term(term_id, errors)
        grade = cls._check_grade(grade_label, errors)

        if course and term and RecordRepository.exists(student_id, course.id, term.id):
            errors.append(f"You already have a record for {course.code} in {term.name}.")

        if errors:
            return ValidationResult(False, errors)

        record = cls(student_id=student_id, course=course, term=term, grade=grade)
        return RecordRepository.add(record, SAVE_FAILED)

    def update(self, term_id, grade_label=None):
        """FR-13 edit: change the term and/or grade; the old values stay on any error."""
        # Imported here, not at the top, to avoid a circular import (the repository imports this model).
        from src.app.repositories.record_repository import RecordRepository

        errors = []
        term = self._check_term(term_id, errors)
        grade = self._check_grade(grade_label, errors)

        if term and RecordRepository.exists(
            self.student_id, self.course_id, term.id, excluding_id=self.id
        ):
            errors.append(f"You already have a record for {self.course.code} in {term.name}.")

        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.term = term
            self.grade = grade

        return RecordRepository.save(SAVE_FAILED, apply)

    def delete(self):
        """FR-13 delete (the page asks for confirmation first)."""
        # Imported here, not at the top, to avoid a circular import (the repository imports this model).
        from src.app.repositories.record_repository import RecordRepository

        return RecordRepository.delete(self, SAVE_FAILED)

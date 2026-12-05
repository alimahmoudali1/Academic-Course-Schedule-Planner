"""CompletedCourseRecord model: a course the student says they finished (FR-13).

Records feed FR-06 (prerequisites), FR-10 (GPA) and FR-14 (progress).
Every FR-13 rule lives here; the controller only passes the form values in
and shows the ValidationResult errors.
"""
import re
from datetime import date, datetime, timezone

from sqlalchemy.exc import SQLAlchemyError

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

    # ----- Queries ------------------------------------------------------------

    @classmethod
    def list_for_student(cls, student_id):
        """The student's records, most recent term first, then by course code.

        Promised to Ahmed Osama (SW): PlanController passes this list to
        SemesterPlan.add_section for the prerequisite check.
        """
        return (
            cls.query.filter_by(student_id=student_id)
            .join(cls.term)
            .join(cls.course)
            .order_by(AcademicTerm.start_date.desc(), Course.code)
            .all()
        )

    @classmethod
    def find_for_student(cls, record_id, student_id):
        """The record only if it belongs to this student, else None (used for the 403 check)."""
        record = db.session.get(cls, record_id)
        if record is None or record.student_id != student_id:
            return None
        return record

    @staticmethod
    def terms_for_form(today=None):
        """Terms a record can be added for: only those that have started, newest first."""
        today = today or date.today()
        return (
            AcademicTerm.query.filter(AcademicTerm.start_date <= today)
            .order_by(AcademicTerm.start_date.desc())
            .all()
        )

    @classmethod
    def exists(cls, student_id, course_id, term_id, excluding_id=None):
        """True if the student already has this course in this term."""
        query = cls.query.filter_by(student_id=student_id, course_id=course_id, term_id=term_id)
        if excluding_id is not None:
            query = query.filter(cls.id != excluding_id)
        return db.session.query(query.exists()).scalar()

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
        term = db.session.get(AcademicTerm, term_id)
        if term is None:
            errors.append("The selected term does not exist.")
            return None
        if not term.has_started():
            errors.append(f"{term.name} has not started yet, so it can't have a completed course.")
        return term

    @staticmethod
    def _check_grade(grade_label, errors):
        """An empty grade is allowed; any other label must be on the scale. Returns it or None."""
        if GradeScale.normalize(grade_label) is None:
            return None
        grade = GradeScale.find(grade_label)
        if grade is None:
            errors.append(f"Grade '{str(grade_label).strip()}' is not on the grading scale.")
        return grade

    # ----- Changes (each returns a ValidationResult) --------------------------

    @classmethod
    def create(cls, student_id, course_code, term_id, grade_label=None):
        """FR-13 add: validate everything, report every reason, save only if all pass."""
        errors = []

        code = normalize_course_code(course_code)
        course = None
        if not code:
            errors.append("Please enter a course code.")
        else:
            course = Course.query.filter_by(code=code).first()
            if course is None:
                errors.append(f"Course {code} was not found in the catalog.")

        term = cls._check_term(term_id, errors)
        grade = cls._check_grade(grade_label, errors)

        if course and term and cls.exists(student_id, course.id, term.id):
            errors.append(f"You already have a record for {course.code} in {term.name}.")

        if errors:
            return ValidationResult(False, errors)

        record = cls(student_id=student_id, course=course, term=term, grade=grade)
        return _save(lambda: db.session.add(record))

    def update(self, term_id, grade_label=None):
        """FR-13 edit: change the term and/or grade; the old values stay on any error."""
        errors = []
        term = self._check_term(term_id, errors)
        grade = self._check_grade(grade_label, errors)

        if term and self.exists(self.student_id, self.course_id, term.id, excluding_id=self.id):
            errors.append(f"You already have a record for {self.course.code} in {term.name}.")

        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.term = term
            self.grade = grade

        return _save(apply)

    def delete(self):
        """FR-13 delete (the page asks for confirmation first)."""
        return _save(lambda: db.session.delete(self))


def _save(change):
    """Apply a change and commit; on a database error roll back so nothing is lost."""
    try:
        change()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return ValidationResult(False, [SAVE_FAILED])
    return ValidationResult(True)

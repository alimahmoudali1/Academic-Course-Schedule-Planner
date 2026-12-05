
"""SemesterPlan model: FR-04, FR-05 and FR-11 (Design v1.1)."""

from datetime import date, datetime

from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.models.course_section import CourseSection
from src.app.models.conflicts import find_all_conflicts, find_conflicts
from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.models.results import MISSING, ValidationResult


SAVE_FAILED = "Save failed. Your plan was not changed."
READ_ONLY = "Plans for past terms are read-only."


# Which sections are in which plan (many-to-many).
planned_sections = db.Table(
    "planned_sections",
    db.Column(
        "plan_id",
        db.Integer,
        db.ForeignKey("semester_plans.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "section_id",
        db.Integer,
        db.ForeignKey("course_sections.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
    db.Column("added_at", db.DateTime, default=datetime.now, nullable=False),
)


def _is_past(term):
    """A term is past when its end date has passed and it is not active."""
    return term.has_ended() and not term.is_active


class SemesterPlan(db.Model):
    __tablename__ = "semester_plans"
    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "term_id",
            name="uq_plan_student_term",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    term_id = db.Column(
        db.Integer,
        db.ForeignKey("academic_terms.id"),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.now,
        nullable=False,
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        nullable=False,
    )

    term = db.relationship("AcademicTerm")
    sections = db.relationship(
        "CourseSection",
        secondary=planned_sections,
    )

    # ----- Finding and creating (FR-04) -----------------------------

    @classmethod
    def find(cls, plan_id):
        return db.session.get(cls, plan_id)

    @classmethod
    def find_for(cls, student_id, term_id):
        return cls.query.filter_by(
            student_id=student_id,
            term_id=term_id,
        ).first()

    @classmethod
    def find_for_student(cls, plan_id, student_id):
        """Find a plan only when it belongs to the given student."""
        return cls.query.filter_by(
            id=plan_id,
            student_id=student_id,
        ).first()

    @classmethod
    def terms_for_new_plan(cls):
        """Return active terms and terms that have not ended."""
        today = date.today()

        return (
            AcademicTerm.query
            .filter(
                db.or_(
                    AcademicTerm.is_active.is_(True),
                    AcademicTerm.end_date >= today,
                )
            )
            .order_by(AcademicTerm.start_date)
            .all()
        )

    @classmethod
    def create(cls, student_id, term_id):
        """Return (ValidationResult, plan). Plan is None when refused."""
        term = db.session.get(AcademicTerm, term_id)

        if term is None:
            return ValidationResult(
                False,
                ["The selected term does not exist."],
            ), None

        if _is_past(term):
            return ValidationResult(
                False,
                ["You cannot create a plan for a past term."],
            ), None

        existing = cls.find_for(student_id, term_id)

        if existing is not None:
            return ValidationResult(True), existing

        plan = cls(
            student_id=student_id,
            term_id=term_id,
        )

        try:
            db.session.add(plan)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            return ValidationResult(
                False,
                ["Save failed. The plan was not created."],
            ), None

        return ValidationResult(True), plan

    # ----- Questions about the plan ---------------------------------

    def is_editable(self):
        return not _is_past(self.term)

    def is_empty(self):
        return not self.sections

    def has_course(self, course_id):
        return any(
            section.course_id == course_id
            for section in self.sections
        )

    def available_sections(self):
        """Return sections in this plan's term that are not already added."""
        existing_ids = {
            section.id
            for section in self.sections
        }

        sections = (
            CourseSection.query
            .filter_by(term_id=self.term_id)
            .order_by(
                CourseSection.course_id,
                CourseSection.section_code,
            )
            .all()
        )

        return [
            section
            for section in sections
            if section.id not in existing_ids
        ]

    def find_conflicts(self, candidate, excluding=None):
        return find_conflicts(
            candidate,
            self.sections,
            excluding,
        )

    def find_all_conflicts(self):
        return find_all_conflicts(self.sections)

    # ----- Changing the plan (FR-05, FR-11) -------------------------

    def add_section_by_id(self, section_id, records):
        """Find a section by ID, then apply all FR-05 validation rules."""
        section = db.session.get(CourseSection, section_id)

        if section is None:
            return ValidationResult(
                False,
                ["The selected section does not exist."],
            )

        return self.add_section(section, records)

    def add_section(self, section, records):
        """FR-05: collect every reason to refuse; save only if none exist."""
        errors = []

        if not self.is_editable():
            errors.append(READ_ONLY)

        if section.term_id != self.term_id:
            errors.append("This section belongs to a different term.")

        if self.has_course(section.course_id):
            errors.append(
                f"{section.course.code} is already in your plan."
            )

        prereq = PrerequisiteChecker.check(
            section.course,
            records,
        )

        if not prereq.allows_add:
            if prereq.status == MISSING:
                codes = ", ".join(
                    course.code
                    for course in prereq.missing
                )
                errors.append(
                    f"Missing prerequisite(s): {codes}."
                )
            else:
                errors.append(
                    "Add your completed courses first so prerequisites "
                    "can be checked."
                )

        for conflict in self.find_conflicts(section):
            other = conflict.section_b

            errors.append(
                f"Conflicts with {other.course.code}-{other.section_code} "
                f"on {conflict.day} "
                f"{conflict.start:%H:%M}–{conflict.end:%H:%M}."
            )

        if errors:
            return ValidationResult(False, errors)

        self.sections.append(section)
        return self._save()

    def remove_section(self, section_id):
        """FR-11: remove one planned section."""
        if not self.is_editable():
            return ValidationResult(
                False,
                [READ_ONLY],
            )

        section = next(
            (
                section
                for section in self.sections
                if section.id == section_id
            ),
            None,
        )

        if section is None:
            return ValidationResult(
                False,
                ["This section is not in your plan."],
            )

        self.sections.remove(section)
        return self._save()

    def _save(self):
        try:
            self.updated_at = datetime.now()
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()
            return ValidationResult(
                False,
                [SAVE_FAILED],
            )

        return ValidationResult(True)

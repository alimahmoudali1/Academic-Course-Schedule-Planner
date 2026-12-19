"""SemesterPlan model: a student's plan for one term (FR-04, FR-05, FR-09, FR-11, FR-12).

Every planner rule lives here; PlanController only reads the form, calls these
methods and shows the ValidationResult. Two rules belong to other models and
are only called from here (Design v1.1, "one rule, one place"):

    prerequisites (FR-06) -> PrerequisiteChecker.check
    time conflicts (FR-07) -> conflicts.find_conflicts / find_all_conflicts
"""
from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import conflicts as conflict_rules
from src.app.models.academic_term import AcademicTerm
from src.app.models.course import Course
from src.app.models.course_section import CourseSection
from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.models.results import MISSING, CopyResult, ValidationResult

READ_ONLY = "Plans for past terms are read-only."
SAVE_FAILED = "Save failed. Your plan was not changed."


def _now():
    return datetime.now(timezone.utc)


# Which sections are in which plan (Design v1.1, table planned_sections).
# Deleting a plan removes its rows (CASCADE); a section that is in a plan
# can't be deleted (RESTRICT).
planned_sections = db.Table(
    "planned_sections",
    db.Column(
        "plan_id", db.Integer,
        db.ForeignKey("semester_plans.id", ondelete="CASCADE"), primary_key=True,
    ),
    db.Column(
        "section_id", db.Integer,
        db.ForeignKey("course_sections.id", ondelete="RESTRICT"), primary_key=True,
    ),
    db.Column(
        "added_at", db.DateTime(timezone=True), nullable=False,
        default=_now, server_default=db.func.now(),
    ),
)


class SemesterPlan(db.Model):
    __tablename__ = "semester_plans"
    __table_args__ = (
        # FR-04: one plan per student per term.
        db.UniqueConstraint("student_id", "term_id", name="uq_plan_student_term"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    term_id = db.Column(
        db.Integer, db.ForeignKey("academic_terms.id", ondelete="RESTRICT"), nullable=False
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_now)

    student = db.relationship("User")
    term = db.relationship("AcademicTerm")
    sections = db.relationship("CourseSection", secondary=planned_sections)

    def __repr__(self):
        return f"<SemesterPlan student={self.student_id} term={self.term_id}>"

    # ----- Queries ------------------------------------------------------------

    @classmethod
    def find(cls, plan_id):
        """The plan with this id, or None."""
        return db.session.get(cls, plan_id)

    @classmethod
    def find_for(cls, student_id, term_id):
        """The student's plan for this term, or None."""
        return cls.query.filter_by(student_id=student_id, term_id=term_id).first()

    @classmethod
    def find_for_student(cls, plan_id, student_id):
        """The plan only if it belongs to this student, else None (used for the 403 check)."""
        plan = cls.find(plan_id)
        if plan is None or plan.student_id != student_id:
            return None
        return plan

    @classmethod
    def list_for_student(cls, student_id):
        """The student's plans, newest term first."""
        return (
            cls.query.filter_by(student_id=student_id)
            .join(cls.term)
            .order_by(AcademicTerm.start_date.desc())
            .all()
        )

    @classmethod
    def history_for(cls, student_id):
        """FR-15: the student's plans, newest term first, or None if they couldn't be loaded."""
        try:
            return cls.list_for_student(student_id)
        except SQLAlchemyError:
            db.session.rollback()  # leave the session usable for the error page
            return None

    @staticmethod
    def find_section(section_id):
        """The section with this id, or None."""
        if section_id is None:
            return None
        return db.session.get(CourseSection, section_id)

    @staticmethod
    def term_is_open(term, today=None):
        """FR-04: plans are allowed for the active term and for terms that haven't ended."""
        return bool(term.is_active) or not term.has_ended(today)

    @classmethod
    def terms_for_form(cls, today=None):
        """Terms a student may create a plan for (active and future), earliest first."""
        terms = AcademicTerm.query.order_by(AcademicTerm.start_date).all()
        return [term for term in terms if cls.term_is_open(term, today)]

    def is_editable(self, today=None):
        """Past-term plans are read-only (FR-04, FR-05, FR-11)."""
        return self.term_is_open(self.term, today)

    def is_empty(self):
        return not self.sections

    def has_course(self, course_id):
        """True if any planned section belongs to this course (one section per course)."""
        return any(section.course_id == course_id for section in self.sections)

    def ordered_sections(self):
        """Planned sections sorted by course code, then section code (for the page)."""
        return sorted(self.sections, key=lambda s: (s.course.code, s.section_code))

    def available_sections(self):
        """Sections of this plan's term that aren't in the plan yet (for the add form)."""
        planned = {section.id for section in self.sections}
        sections = (
            CourseSection.query.filter_by(term_id=self.term_id)
            .join(CourseSection.course)
            .order_by(Course.code, CourseSection.section_code)
            .all()
        )
        return [section for section in sections if section.id not in planned]

    def total_credits(self):
        """Credit hours of the planned courses (shown on the plan page)."""
        return sum(section.course.credits for section in self.sections)

    def find_conflicts(self, candidate, excluding=None):
        """FR-07: conflicts between `candidate` and this plan (rule in conflicts.py)."""
        return conflict_rules.find_conflicts(candidate, self.sections, excluding)

    def find_all_conflicts(self):
        """FR-07: conflicting pairs inside this plan (rule in conflicts.py)."""
        return conflict_rules.find_all_conflicts(self.sections)

    # ----- Changes (each returns a ValidationResult) --------------------------

    @classmethod
    def create(cls, student_id, term_id):
        """FR-04: create an empty plan. Returns (ValidationResult, plan or None).

        If the student already has a plan for that term, it is returned instead of
        creating a duplicate (also for a past term, where it opens read-only).
        """
        if term_id in (None, ""):
            return ValidationResult(False, ["Please choose a term."]), None
        term = db.session.get(AcademicTerm, term_id)
        if term is None:
            return ValidationResult(False, ["The selected term does not exist."]), None

        existing = cls.find_for(student_id, term.id)
        if existing is not None:
            return ValidationResult(True), existing

        if not cls.term_is_open(term):
            return ValidationResult(False, [READ_ONLY]), None

        plan = cls(student_id=student_id, term=term)
        result = _save(lambda: db.session.add(plan))
        return result, (plan if result.ok else None)

    def add_section(self, section, records):
        """FR-05: add `section` only if every check passes; report every reason.

        Order (SRS FR-05): editable plan, same term, duplicate course,
        prerequisites (FR-06), time conflicts (FR-07). Nothing changes on a refusal.
        """
        errors = []
        if not self.is_editable():
            errors.append(READ_ONLY)
        if section is None:
            errors.append("That section does not exist.")
            return ValidationResult(False, errors)

        code = section.course.code
        if section.term_id != self.term_id:
            errors.append(f"{code}-{section.section_code} belongs to a different term.")
        if self.has_course(section.course_id):
            errors.append(f"{code} is already in your plan.")

        prereq = PrerequisiteChecker.check(section.course, records)
        if not prereq.allows_add:
            if prereq.status == MISSING:
                missing = ", ".join(course.code for course in prereq.missing)
                errors.append(f"Missing prerequisite(s) for {code}: {missing}.")
            else:  # UNDETERMINED: the student has no completed records yet
                errors.append(
                    f"Can't check prerequisites for {code} yet: "
                    "add your completed courses first."
                )

        for conflict in self.find_conflicts(section):
            other = conflict.section_b  # the planned section it clashes with
            errors.append(
                f"Conflicts with {other.course.code}-{other.section_code} on "
                f"{conflict.day} {conflict.start:%H:%M}–{conflict.end:%H:%M}."
            )

        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.sections.append(section)
            self.updated_at = _now()

        return _save(apply)

    def remove_section(self, section_id):
        """FR-11: remove a planned section. No other checks run."""
        if not self.is_editable():
            return ValidationResult(False, [READ_ONLY])
        section = next((s for s in self.sections if s.id == section_id), None)
        if section is None:
            return ValidationResult(False, ["That section is not in your plan."])

        def apply():
            self.sections.remove(section)
            self.updated_at = _now()

        return _save(apply)

    # ----- FR-12 Change a selected course section (Ahmed Osama SW) ------------

    def planned_section_for(self, course_id):
        """The planned section of this course, or None (one section per course, FR-05)."""
        return next((s for s in self.sections if s.course_id == course_id), None)

    def alternatives_for(self, course_id):
        """FR-12: the other sections of a planned course in this term, each with its conflicts.

        Returns a list of (section, conflicts); an empty conflicts list means "Fits".
        The section being replaced is ignored by the conflict check (FR-07, excluding=).
        """
        current = self.planned_section_for(course_id)
        if current is None:
            return []
        options = [
            section for section in current.course.sections
            if section.term_id == self.term_id and section.id != current.id
        ]
        options.sort(key=lambda s: s.section_code)
        return [(section, self.find_conflicts(section, excluding=current.id)) for section in options]

    def change_section(self, old_section_id, new_section):
        """FR-12: replace a planned section with another section of the same course, atomically.

        Only the conflict check runs (prerequisites are not re-checked: same course).
        On any refusal or save failure the old section stays in the plan.
        """
        if not self.is_editable():
            return ValidationResult(False, [READ_ONLY])
        old = next((s for s in self.sections if s.id == old_section_id), None)
        if old is None:
            return ValidationResult(False, ["That section is not in your plan."])
        if new_section is None:
            return ValidationResult(False, ["That section does not exist."])

        code = old.course.code
        errors = []
        if new_section.course_id != old.course_id:
            errors.append(f"Choose another section of {code}.")
        elif new_section.id == old.id:
            errors.append(f"{code}-{old.section_code} is already in your plan.")
        if new_section.term_id != self.term_id:
            errors.append(f"{new_section.course.code}-{new_section.section_code} belongs to a different term.")
        if errors:
            return ValidationResult(False, errors)

        for conflict in self.find_conflicts(new_section, excluding=old.id):
            other = conflict.section_b
            errors.append(
                f"{code}-{new_section.section_code} conflicts with {other.course.code}-{other.section_code} on "
                f"{conflict.day} {conflict.start:%H:%M}–{conflict.end:%H:%M}."
            )
        if errors:
            return ValidationResult(False, errors)

        def apply():  # one transaction: remove the old section and add the new one
            self.sections.remove(old)
            self.sections.append(new_section)
            self.updated_at = _now()

        return _save(apply)

    # ----- FR-25 Copy a plan to another term (Ahmed Osama SW) -----------------

    def copy_to(self, term_id):
        """FR-25: a new plan in an editable term with the same course and section codes.

        Each section goes through the FR-05 checks (prerequisites, conflicts with the sections
        already copied). Sections that pass are saved in one transaction; every section that
        couldn't be copied is listed with its reason. The source plan never changes.
        """
        from src.app.repositories import RecordRepository  # Team Rule 5: no circular import

        term = db.session.get(AcademicTerm, term_id) if term_id else None
        if term is None:
            return CopyResult(errors=["Please choose a term."])
        if not self.term_is_open(term):
            return CopyResult(errors=["You can only copy a plan to the current or a future term."])
        if term.id == self.term_id:
            return CopyResult(errors=["Choose a different term to copy this plan to."])
        if self.find_for(self.student_id, term.id) is not None:
            return CopyResult(errors=[f"You already have a plan for {term.name}."])

        records = RecordRepository.list_for_student(self.student_id)
        copied, skipped = [], []
        for section in self.ordered_sections():
            label = f"{section.course.code}-{section.section_code}"
            target = CourseSection.query.filter_by(
                course_id=section.course_id, term_id=term.id, section_code=section.section_code
            ).first()
            if target is None:
                offered = any(s.term_id == term.id for s in section.course.sections)
                reason = (f"Section {section.section_code} is not offered in {term.name}." if offered
                          else f"{section.course.code} is not offered in {term.name}.")
                skipped.append((label, reason))
                continue
            prereq = PrerequisiteChecker.check(target.course, records)
            if not prereq.allows_add:
                reason = (f"Missing prerequisite(s): {', '.join(c.code for c in prereq.missing)}."
                          if prereq.status == MISSING else
                          "Can't check prerequisites yet: add your completed courses first.")
                skipped.append((label, reason))
                continue
            clashes = conflict_rules.find_conflicts(target, copied)
            if clashes:
                c = clashes[0]
                skipped.append((label, f"Conflicts with {c.section_b.course.code}-{c.section_b.section_code} "
                                       f"on {c.day} {c.start:%H:%M}–{c.end:%H:%M}."))
                continue
            copied.append(target)

        if not copied:
            return CopyResult(skipped=skipped, errors=["Nothing could be copied."])

        plan = SemesterPlan(student_id=self.student_id, term=term)
        plan.sections.extend(copied)
        result = _save(lambda: db.session.add(plan))
        if not result.ok:
            return CopyResult(skipped=skipped, errors=result.errors)
        return CopyResult(plan=plan, copied=copied, skipped=skipped)


def _save(change):
    """Apply a change and commit; on a database error roll back so the plan is unchanged."""
    try:
        change()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return ValidationResult(False, [SAVE_FAILED])
    return ValidationResult(True)

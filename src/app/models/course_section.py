"""CourseSection model: one offering of a course in an academic term, Design v1.1.

The admin rules for FR-17 (sections and sessions) and FR-18 (capacity) are at
the end of the class.
"""
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.models.course import Course
from src.app.models.results import ValidationResult
from src.app.models.schedule_session import DAY_ORDER, ScheduleSession

SAVE_FAILED = "Save failed. Nothing was changed."


class CourseSection(db.Model):
    __tablename__ = "course_sections"
    __table_args__ = (
        db.UniqueConstraint("course_id", "term_id", "section_code", name="uq_course_section"),
    )

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("academic_terms.id"), nullable=False)
    section_code = db.Column(db.String(10), nullable=False)  # e.g. "01"
    instructor = db.Column(db.String(80), default="TBA")
    capacity = db.Column(db.Integer, default=0, nullable=False)  # metadata only (FR-18)

    course = db.relationship("Course", back_populates="sections")
    term = db.relationship("AcademicTerm", back_populates="sections")
    sessions = db.relationship(
        "ScheduleSession", back_populates="section", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<CourseSection {self.course.code}-{self.section_code}>"

    @property
    def ordered_sessions(self):
        return sorted(
            self.sessions,
            key=lambda s: (
                DAY_ORDER.index(s.day_of_week) if s.day_of_week in DAY_ORDER else 99,
                s.start_time,
            ),
        )

    # ----- FR-17 / FR-18 admin rules (Ziad Massad) ---------------------------

    @property
    def label(self):
        """For messages, e.g. "CSAI 203-01"."""
        return f"{self.course.code}-{self.section_code}"

    @classmethod
    def find(cls, section_id):
        """The section with this id, or None."""
        if section_id is None:
            return None
        return db.session.get(cls, section_id)

    @classmethod
    def list_for(cls, term_id=None, course_id=None):
        """Sections, optionally of one term and/or one course, sorted by course code."""
        query = cls.query.join(cls.course)
        if term_id is not None:
            query = query.filter(cls.term_id == term_id)
        if course_id is not None:
            query = query.filter(cls.course_id == course_id)
        return query.order_by(Course.code, cls.section_code).all()

    @classmethod
    def exists_duplicate(cls, course_id, term_id, section_code, excluding_id=None):
        """True if the course already has this section code in this term (FR-17)."""
        query = cls.query.filter_by(course_id=course_id, term_id=term_id, section_code=section_code)
        if excluding_id is not None:
            query = query.filter(cls.id != excluding_id)
        return db.session.query(query.exists()).scalar()

    @staticmethod
    def parse_capacity(value, errors):
        """FR-18: a whole number of 0 or more; returns it, or None and adds an error."""
        text = str(value if value is not None else "").strip()
        if text.isdigit():
            return int(text)
        errors.append("Capacity must be a whole number of 0 or more.")
        return None

    def set_capacity(self, value):
        """FR-18 / UC-19: an invalid value is refused and the old value kept.

        Capacity is information only: it never limits planning and reserves no seat.
        """
        errors = []
        capacity = self.parse_capacity(value, errors)
        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.capacity = capacity

        return _save(apply)

    def count_plans_using(self):
        """How many student plans contain this section (blocks a delete, FR-17).

        Reads the planned_sections table from the planner (FR-04/FR-05). Until the
        planner is installed there is no such table, so no plan can use a section.
        """
        table = db.metadata.tables.get("planned_sections")
        if table is None or self.id is None:
            return 0
        return db.session.query(db.func.count()).select_from(table).filter(
            table.c.section_id == self.id
        ).scalar()

    @classmethod
    def _read_fields(cls, section_code, instructor, capacity, session_rows, errors):
        """Check the section fields and build its sessions; returns them cleaned."""
        section_code = str(section_code or "").strip().upper()
        if not section_code:
            errors.append("Section code is required.")
        elif len(section_code) > 10:
            errors.append("Section code must be at most 10 characters.")

        instructor = str(instructor or "").strip() or "TBA"
        if len(instructor) > 80:
            errors.append("Instructor must be at most 80 characters.")

        capacity = cls.parse_capacity(capacity, errors)

        sessions = []
        rows = [row for row in (session_rows or []) if not ScheduleSession.is_blank_row(row)]
        if not rows:
            errors.append("A section needs at least 1 session.")
        for number, row in enumerate(rows, start=1):
            session, session_errors = ScheduleSession.from_form(row, number)
            sessions.append(session)
            errors.extend(session_errors)
        return section_code, instructor, capacity, sessions

    @classmethod
    def create(cls, course_id, term_id, section_code, instructor, capacity, session_rows):
        """FR-17 / SD-6: check everything, then save the section and all its sessions together."""
        errors = []
        course = db.session.get(Course, course_id) if course_id else None
        if course is None:
            errors.append("Please choose an existing course.")
        term = db.session.get(AcademicTerm, term_id) if term_id else None
        if term is None:
            errors.append("Please choose an existing term.")

        section_code, instructor, capacity, sessions = cls._read_fields(
            section_code, instructor, capacity, session_rows, errors
        )
        if course and term and section_code and cls.exists_duplicate(course.id, term.id, section_code):
            errors.append(f"Section {course.code}-{section_code} already exists in {term.name}.")

        if errors:
            return ValidationResult(False, errors)

        section = cls(course=course, term=term, section_code=section_code,
                      instructor=instructor, capacity=capacity)
        section.sessions = sessions
        return _save(lambda: db.session.add(section))

    def update(self, section_code, instructor, capacity, session_rows):
        """FR-17 edit: section, capacity and sessions change together, or nothing changes.

        Changing times is allowed even when plans use the section; those plans then
        show the conflict from FR-07.
        """
        errors = []
        section_code, instructor, capacity, sessions = self._read_fields(
            section_code, instructor, capacity, session_rows, errors
        )
        if section_code and self.exists_duplicate(
            self.course_id, self.term_id, section_code, excluding_id=self.id
        ):
            errors.append(f"Section {self.course.code}-{section_code} already exists in {self.term.name}.")

        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.section_code = section_code
            self.instructor = instructor
            self.capacity = capacity
            self.sessions = sessions  # the old sessions are deleted (delete-orphan)

        return _save(apply)

    def delete(self):
        """FR-17 delete: refused while any student plan uses the section."""
        plans = self.count_plans_using()
        if plans:
            return ValidationResult(False, [
                f"{self.label} can't be deleted: it is in {plans} student "
                f"plan{'' if plans == 1 else 's'}."
            ])
        return _save(lambda: db.session.delete(self))


def _save(change):
    """Apply a change and commit; on a database error roll back so nothing changes."""
    try:
        change()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return ValidationResult(False, [SAVE_FAILED])
    return ValidationResult(True)

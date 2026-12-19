"""Course model and the catalog queries used by FR-01, FR-02 and FR-03.

The admin rules for FR-16 (create, update, delete) and FR-19 (prerequisite
rules) are at the end of the class.
"""
import re

from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.results import ValidationResult

SAVE_FAILED = "Save failed. Nothing was changed."

# FR-16: 2 to 5 capital letters, a space and 3 digits, for example "CSAI 203".
CODE_PATTERN = re.compile(r"^[A-Z]{2,5} \d{3}$")
MIN_CREDITS, MAX_CREDITS = 1, 6

# Self-referencing many-to-many link: a course can require many courses,
# and can be required by many courses (SRS 3.3: "prerequisite for Course 0..*").
course_prerequisites = db.Table(
    "course_prerequisites",
    db.Column("course_id", db.Integer, db.ForeignKey("courses.id"), primary_key=True),
    db.Column("prerequisite_id", db.Integer, db.ForeignKey("courses.id"), primary_key=True),
)


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    credits = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(10), nullable=False, index=True)

    sections = db.relationship(
        "CourseSection", back_populates="course", cascade="all, delete-orphan"
    )
    prerequisites = db.relationship(
        "Course",
        secondary=course_prerequisites,
        primaryjoin=id == course_prerequisites.c.course_id,
        secondaryjoin=id == course_prerequisites.c.prerequisite_id,
        backref="required_by",
    )

    def __repr__(self):
        return f"<Course {self.code}>"

    def sections_in(self, term):
        """Sections of this course offered in the given academic term."""
        if term is None:
            return []
        return [s for s in self.sections if s.term_id == term.id]

    # ----- Catalog queries -------------------------------------------------

    @classmethod
    def find(cls, course_id):
        """The course with this id, or None."""
        return db.session.get(cls, course_id)

    @classmethod
    def count(cls):
        """Number of courses in the catalog."""
        return cls.query.count()

    @classmethod
    def search(cls, keyword=None, department=None, credits=None):
        """FR-01 / FR-02: return catalog courses matching the keyword and filters.

        - keyword matches the course code or title (case-insensitive).
        - an empty keyword and no filters return the full catalog.
        """
        query = cls.query
        keyword = (keyword or "").strip()
        if keyword:
            pattern = f"%{keyword}%"
            # Also match codes typed without the space, e.g. "CSAI203".
            compact = f"%{keyword.replace(' ', '')}%"
            query = query.filter(
                or_(
                    cls.code.ilike(pattern),
                    db.func.replace(cls.code, " ", "").ilike(compact),
                    cls.title.ilike(pattern),
                )
            )
        if department:
            query = query.filter(cls.department == department)
        if credits is not None:
            query = query.filter(cls.credits == credits)
        return query.order_by(cls.code)

    @classmethod
    def search_page(cls, keyword=None, department=None, credits=None, page=1, per_page=12):
        """FR-01/FR-02: one page of search results."""
        return cls.search(keyword, department, credits).paginate(
            page=page, per_page=per_page, error_out=False
        )

    @classmethod
    def departments(cls):
        """Distinct department codes, used to fill the filter drop-down."""
        rows = db.session.query(cls.department).distinct().order_by(cls.department)
        return [row[0] for row in rows]

    @classmethod
    def credit_values(cls):
        """Distinct credit-hour values, used to fill the filter drop-down."""
        rows = db.session.query(cls.credits).distinct().order_by(cls.credits)
        return [row[0] for row in rows]

    # ----- FR-16 Manage course catalog (Ziad Massad) -------------------------

    @staticmethod
    def normalize_code(raw):
        """Turn "csai203" or " Csai  203 " into "CSAI 203"; other text is only trimmed and uppercased."""
        text = " ".join(str(raw or "").upper().split())
        match = re.match(r"^([A-Z]{2,5}) ?(\d{3})$", text)
        return f"{match.group(1)} {match.group(2)}" if match else text

    @classmethod
    def find_by_code(cls, code):
        """The course with this code (any spacing or case), or None."""
        return cls.query.filter_by(code=cls.normalize_code(code)).first()

    @classmethod
    def all_for_admin(cls):
        """Every course, sorted by code (Manage Courses page and course pickers)."""
        return cls.query.order_by(cls.code).all()

    @staticmethod
    def _read_fields(title, department, credits, errors):
        """Check the editable fields; returns them cleaned (or None where invalid)."""
        title = str(title or "").strip()
        if not title:
            errors.append("Title is required.")
        elif len(title) > 120:
            errors.append("Title must be at most 120 characters.")

        department = str(department or "").strip().upper()
        if not department:
            errors.append("Department is required.")
        elif len(department) > 10:
            errors.append("Department must be at most 10 characters.")

        text = str(credits if credits is not None else "").strip()
        value = int(text) if text.isdigit() else None
        if value is None or not MIN_CREDITS <= value <= MAX_CREDITS:
            errors.append(f"Credits must be a whole number from {MIN_CREDITS} to {MAX_CREDITS}.")
            value = None
        return title, department, value

    @classmethod
    def create(cls, code, title, department, credits, description=""):
        """FR-16 add: check every field, report every reason, save only if all pass."""
        errors = []
        code = cls.normalize_code(code)
        if not code:
            errors.append("Course code is required.")
        elif not CODE_PATTERN.match(code):
            errors.append(
                f'Course code "{code}" must be 2 to 5 capital letters, a space and 3 digits '
                "(for example CSAI 203)."
            )
        elif cls.find_by_code(code) is not None:
            errors.append(f"Course {code} already exists.")

        title, department, credits = cls._read_fields(title, department, credits, errors)
        if errors:
            return ValidationResult(False, errors)

        course = cls(code=code, title=title, department=department, credits=credits,
                     description=str(description or "").strip())
        return _save(lambda: db.session.add(course))

    def update(self, title, department, credits, description=""):
        """FR-16 edit: the code can't be changed; the old values stay on any error."""
        errors = []
        title, department, credits = self._read_fields(title, department, credits, errors)
        if errors:
            return ValidationResult(False, errors)

        def apply():
            self.title = title
            self.department = department
            self.credits = credits
            self.description = str(description or "").strip()

        return _save(apply)

    def usage(self):
        """What still uses this course: every reason that blocks a delete (FR-16)."""
        from src.app.models.completed_course_record import CompletedCourseRecord  # avoids a circular import

        reasons = []
        if self.sections:
            reasons.append(f"{self.code} has {_plural(len(self.sections), 'section')}.")
        records = CompletedCourseRecord.query.filter_by(course_id=self.id).count()
        if records:
            reasons.append(f"{self.code} is in {_plural(records, 'completed-course record')}.")
        required_by = sorted(course.code for course in self.required_by)
        if required_by:
            reasons.append(f"{self.code} is a prerequisite of {', '.join(required_by)}.")
        return reasons

    def delete(self):
        """FR-16 delete: refused while the course is in use; also removes its own prerequisite rules."""
        reasons = self.usage()
        if reasons:
            return ValidationResult(False, [f"{self.code} can't be deleted while it is in use."] + reasons)

        def apply():
            self.prerequisites = []  # its own rules go with it
            db.session.delete(self)

        return _save(apply)

    # ----- FR-19 Manage course prerequisites (Ziad Massad) --------------------

    def cycle_path(self, prerequisite):
        """Codes of the loop that "self requires prerequisite" would close, or None.

        Adding the rule makes a cycle when `self` can already be reached from
        `prerequisite` by following prerequisites (directly or through other
        courses). The path starts and ends with self.code, for the message.
        """
        stack = [(prerequisite, [self.code, prerequisite.code])]
        seen = set()
        while stack:
            course, path = stack.pop()
            if course.id == self.id:
                return path
            if course.id in seen:
                continue
            seen.add(course.id)
            for required in course.prerequisites:
                stack.append((required, path + [required.code]))
        return None

    def add_prerequisite(self, prerequisite):
        """FR-19 add: refused with the reason and the courses involved; old rules kept on failure."""
        if prerequisite is None:
            return ValidationResult(False, ["Please choose an existing course as the prerequisite."])
        if prerequisite.id == self.id:
            return ValidationResult(False, [f"{self.code} can't require itself."])
        if prerequisite in self.prerequisites:
            return ValidationResult(False, [f"{prerequisite.code} is already a prerequisite of {self.code}."])
        path = self.cycle_path(prerequisite)
        if path is not None:
            loop = " -> ".join(path)
            return ValidationResult(False, [
                f"{prerequisite.code} can't be a prerequisite of {self.code}: "
                f"it would create a cycle ({loop})."
            ])
        return _save(lambda: self.prerequisites.append(prerequisite))

    def remove_prerequisite(self, prerequisite):
        """FR-19 remove: only an existing rule can be removed."""
        if prerequisite is None or prerequisite not in self.prerequisites:
            code = prerequisite.code if prerequisite is not None else "That course"
            return ValidationResult(False, [f"{code} is not a prerequisite of {self.code}."])
        return _save(lambda: self.prerequisites.remove(prerequisite))

    def prerequisite_choices(self):
        """Courses an admin may add as a prerequisite: every other course not already required."""
        taken = {course.id for course in self.prerequisites} | {self.id}
        return [course for course in Course.all_for_admin() if course.id not in taken]


def _plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def _save(change):
    """Apply a change and commit; on a database error roll back so nothing changes."""
    try:
        change()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return ValidationResult(False, [SAVE_FAILED])
    return ValidationResult(True)

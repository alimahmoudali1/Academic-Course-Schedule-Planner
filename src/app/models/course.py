"""Course model and the catalog queries used by FR-01, FR-02 and FR-03."""
from sqlalchemy import or_

from src.app.extensions import db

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

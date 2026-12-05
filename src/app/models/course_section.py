"""CourseSection model: one offering of a course in an academic term, Design v1.1."""
from src.app.extensions import db
from src.app.models.schedule_session import DAY_ORDER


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

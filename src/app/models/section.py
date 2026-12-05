"""Section and ScheduleSession models.

A Section is one offering of a course in a semester (with its own capacity).
A ScheduleSession is one weekly meeting of that section (SRS 3.3).
"""
from src.app.extensions import db

DAY_ORDER = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]


class Section(db.Model):
    __tablename__ = "sections"
    __table_args__ = (
        db.UniqueConstraint("course_id", "semester_id", "number", name="uq_section"),
    )

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    semester_id = db.Column(db.Integer, db.ForeignKey("semesters.id"), nullable=False)
    number = db.Column(db.String(10), nullable=False)  # e.g. "01"
    instructor = db.Column(db.String(80), default="TBA")
    capacity = db.Column(db.Integer, default=0, nullable=False)  # metadata only (FR-18)

    course = db.relationship("Course", back_populates="sections")
    semester = db.relationship("Semester", back_populates="sections")
    sessions = db.relationship(
        "ScheduleSession", back_populates="section", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Section {self.course.code}-{self.number}>"

    @property
    def ordered_sessions(self):
        return sorted(
            self.sessions,
            key=lambda s: (DAY_ORDER.index(s.day) if s.day in DAY_ORDER else 99, s.start_time),
        )


class ScheduleSession(db.Model):
    __tablename__ = "schedule_sessions"

    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id"), nullable=False)
    session_type = db.Column(db.String(15), default="Lecture")  # Lecture / Lab / Tutorial
    day = db.Column(db.String(3), nullable=False)  # Sat, Sun, Mon, ...
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(20), default="TBA")

    section = db.relationship("Section", back_populates="sessions")

    def time_range(self):
        return f"{self.start_time:%H:%M}–{self.end_time:%H:%M}"

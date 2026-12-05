"""ScheduleSession model: one weekly meeting of a course section, Design v1.1."""
from src.app.extensions import db

DAY_ORDER = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]


class ScheduleSession(db.Model):
    __tablename__ = "schedule_sessions"

    id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("course_sections.id"), nullable=False)
    session_type = db.Column(db.String(15), default="Lecture")  # Lecture / Lab / Tutorial
    day_of_week = db.Column(db.String(3), nullable=False)  # Sat, Sun, Mon, ...
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(20), default="TBA")

    section = db.relationship("CourseSection", back_populates="sessions")

    def time_range(self):
        return f"{self.start_time:%H:%M}–{self.end_time:%H:%M}"

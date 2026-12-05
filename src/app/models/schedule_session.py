"""ScheduleSession model: one weekly meeting of a course section, Design v1.1."""
from datetime import datetime

from src.app.extensions import db
from src.app.models.results import ValidationResult

DAY_ORDER = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]
SESSION_TYPES = ["Lecture", "Lab", "Tutorial"]  # FR-17


def _parse_time(value):
    """Parse "09:00" (or "09:00:00") into a time; anything else gives None."""
    text = str(value or "").strip()
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, pattern).time()
        except ValueError:
            continue
    return None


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

    # ----- FR-17 rules (Ziad Massad) ----------------------------------------

    def validate(self):
        """FR-17: a known type, a weekday, start before end, and a short room name."""
        errors = []
        if self.session_type not in SESSION_TYPES:
            errors.append("type must be Lecture, Lab or Tutorial.")
        if self.day_of_week not in DAY_ORDER:
            errors.append("please pick a weekday.")
        if self.start_time is None or self.end_time is None:
            errors.append("start and end times are required (HH:MM).")
        elif self.start_time >= self.end_time:
            errors.append("the start time must be before the end time.")
        if self.room and len(self.room) > 20:
            errors.append("the room must be at most 20 characters.")
        return ValidationResult(not errors, errors)

    @staticmethod
    def is_blank_row(row):
        """True for an empty session row of the form (it is skipped)."""
        return not any(str(row.get(key) or "").strip() for key in ("day", "start", "end", "room"))

    @classmethod
    def from_form(cls, row, number):
        """Build an unsaved session from one form row; returns (session, errors).

        `row` has the keys type, day, start, end and room (strings from the form).
        Each error starts with "Session <number>:" so the admin knows which row is wrong.
        """
        session = cls(
            session_type=str(row.get("type") or "").strip(),
            day_of_week=str(row.get("day") or "").strip(),
            start_time=_parse_time(row.get("start")),
            end_time=_parse_time(row.get("end")),
            room=str(row.get("room") or "").strip() or "TBA",
        )
        errors = [f"Session {number}: {error}" for error in session.validate().errors]
        return session, errors

"""Model layer. Import every model here so create_all() builds all tables."""
from src.app.models.course import Course, course_prerequisites
from src.app.models.semester import Semester
from src.app.models.section import Section, ScheduleSession

__all__ = [
    "Course",
    "course_prerequisites",
    "Semester",
    "Section",
    "ScheduleSession",
]

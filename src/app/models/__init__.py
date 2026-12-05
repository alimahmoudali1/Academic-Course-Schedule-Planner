
"""Model layer. Import every model here so create_all() builds all tables."""

from src.app.models.course import Course, course_prerequisites
from src.app.models.academic_term import AcademicTerm
from src.app.models.course_section import CourseSection
from src.app.models.schedule_session import ScheduleSession
from src.app.models.semester_plan import SemesterPlan, planned_sections

__all__ = [
    "Course",
    "course_prerequisites",
    "AcademicTerm",
    "CourseSection",
    "ScheduleSession",
    "SemesterPlan",
    "planned_sections",
]

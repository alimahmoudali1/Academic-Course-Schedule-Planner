"""FR-24 Student Dashboard (UC-25): a read-only summary of the student's progress.

StudentDashboard.build(student) gathers the GPA (FR-10), the completed credits
(FR-13) and the active-term plan (FR-04, FR-09, FR-07) into one DashboardSummary.
It only reads: it never saves or changes anything. Reads go through
RecordRepository, GradeRepository and the existing model methods, so this file
has no queries of its own.

If the database fails, SQLAlchemyError is not caught here: the controller shows
the error page ("We couldn't load your dashboard.").
"""
from dataclasses import dataclass, field

from src.app.models.academic_term import AcademicTerm
from src.app.models.gpa_calculator import GpaCalculator, GpaEntry, ScaleGradingStrategy
from src.app.models.semester_plan import SemesterPlan
from src.app.repositories import GradeRepository, RecordRepository

# The one "Next step" line (first rule that applies wins).
STEP_ADD_RECORDS = "Add your completed courses so prerequisites and your GPA can be checked."
STEP_NO_TERM = "No term is active yet. Browse the course catalog while you wait."
STEP_CREATE_PLAN = "Create your plan for {term}."
STEP_ADD_SECTIONS = "Your plan is empty. Add sections from the course catalog."
STEP_FIX_CONFLICTS = "Fix the time conflicts in your plan."
STEP_ALL_GOOD = "Your plan has no conflicts. Check your weekly timetable."


@dataclass
class DashboardSummary:
    """What the dashboard page shows. None means "nothing to show yet"."""

    gpa: object = None                 # Decimal with 2 places, or None (no graded courses)
    completed_credits: int = 0         # credits of records that count as completed (not F)
    record_count: int = 0              # number of completed-course records (SRS v2 FR-24)
    active_term: object = None         # AcademicTerm, or None when no term exists
    plan: object = None                # the student's SemesterPlan for the active term, or None
    planned_credits: int = 0           # FR-09
    planned_courses: int = 0
    conflicts: list = field(default_factory=list)   # FR-07, every conflicting pair once
    message: str = ""                  # the "Next step" line


class StudentDashboard:
    @staticmethod
    def build(student):
        """Return the DashboardSummary for `student`. Read-only."""
        records = RecordRepository.list_for_student(student.id)

        # GPA on graded records only: the calculator skips pass/fail and blank grades.
        entries = [GpaEntry.from_record(record) for record in records]
        result = GpaCalculator(ScaleGradingStrategy(GradeRepository.all())).calculate(entries)

        summary = DashboardSummary(
            gpa=result.gpa,
            completed_credits=sum(
                record.course.credits for record in records if record.counts_as_completed()
            ),
            record_count=len(records),
            active_term=AcademicTerm.get_active(),
        )

        if summary.active_term is not None:
            summary.plan = SemesterPlan.find_for(student.id, summary.active_term.id)
        if summary.plan is not None:
            summary.planned_credits = summary.plan.total_credits()
            summary.planned_courses = len(summary.plan.sections)
            summary.conflicts = summary.plan.find_all_conflicts()

        summary.message = StudentDashboard._next_step(summary, has_records=bool(records))
        return summary

    @staticmethod
    def _next_step(summary, has_records):
        if not has_records:
            return STEP_ADD_RECORDS
        if summary.active_term is None:
            return STEP_NO_TERM
        if summary.plan is None:
            return STEP_CREATE_PLAN.format(term=summary.active_term.name)
        if summary.planned_courses == 0:
            return STEP_ADD_SECTIONS
        if summary.conflicts:
            return STEP_FIX_CONFLICTS
        return STEP_ALL_GOOD

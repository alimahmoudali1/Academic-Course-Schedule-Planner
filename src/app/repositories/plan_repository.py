"""PlanRepository: semester-plan queries (FR-04, FR-15, FR-25; bonus 1C)."""
from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.models.semester_plan import SemesterPlan
from src.app.repositories.base_repository import BaseRepository


class PlanRepository(BaseRepository):

    @staticmethod
    def find(plan_id):
        """The plan with this id, or None."""
        return db.session.get(SemesterPlan, plan_id) if plan_id is not None else None

    @staticmethod
    def find_for(student_id, term_id):
        """The student's plan for a term, or None (one plan per student per term)."""
        return SemesterPlan.query.filter_by(student_id=student_id, term_id=term_id).first()

    @staticmethod
    def list_for_student(student_id):
        """The student's plans, newest term first (FR-15)."""
        return (
            SemesterPlan.query.filter_by(student_id=student_id)
            .join(SemesterPlan.term)
            .order_by(AcademicTerm.start_date.desc())
            .all()
        )

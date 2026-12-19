"""RecordRepository: database work for completed course records (FR-13).

The FR-13 rules stay in CompletedCourseRecord; this class only runs queries
and, through BaseRepository, saves. Controllers call it for reads, e.g.
PlanController passes list_for_student() to SemesterPlan.add_section (FR-05).
"""
from datetime import date

from src.app.extensions import db
from src.app.models.academic_term import AcademicTerm
from src.app.models.completed_course_record import CompletedCourseRecord
from src.app.models.course import Course
from src.app.models.grade_scale import GradeScale
from src.app.repositories.base_repository import BaseRepository


class RecordRepository(BaseRepository):

    @staticmethod
    def list_for_student(student_id):
        """The student's records, most recent term first, then by course code."""
        return (
            CompletedCourseRecord.query.filter_by(student_id=student_id)
            .join(CompletedCourseRecord.term)
            .join(CompletedCourseRecord.course)
            .order_by(AcademicTerm.start_date.desc(), Course.code)
            .all()
        )

    @staticmethod
    def find_for_student(record_id, student_id):
        """The record only if it belongs to this student, else None (used for the 403 check)."""
        record = db.session.get(CompletedCourseRecord, record_id)
        if record is None or record.student_id != student_id:
            return None
        return record

    @staticmethod
    def exists(student_id, course_id, term_id, excluding_id=None):
        """True if the student already has this course in this term.

        excluding_id skips one record, so editing a record doesn't count it as its own duplicate.
        """
        query = CompletedCourseRecord.query.filter_by(
            student_id=student_id, course_id=course_id, term_id=term_id
        )
        if excluding_id is not None:
            query = query.filter(CompletedCourseRecord.id != excluding_id)
        return db.session.query(query.exists()).scalar()

    @staticmethod
    def terms_for_form(today=None):
        """Terms a record can be added for: only those that have started, newest first."""
        today = today or date.today()
        return (
            AcademicTerm.query.filter(AcademicTerm.start_date <= today)
            .order_by(AcademicTerm.start_date.desc())
            .all()
        )

    @staticmethod
    def uses_grade(label):
        """True if any completed-course record has this grade label (FR-23)."""
        query = CompletedCourseRecord.query.join(CompletedCourseRecord.grade).filter(
            GradeScale.grade_label == label
        )
        return db.session.query(query.exists()).scalar()

    @staticmethod
    def count_for_course(course_id):
        """How many completed-course records name this course (blocks a course delete, FR-16)."""
        return CompletedCourseRecord.query.filter_by(course_id=course_id).count()

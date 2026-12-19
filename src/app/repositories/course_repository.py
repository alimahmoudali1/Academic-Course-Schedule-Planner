"""CourseRepository: every catalog query (FR-01, FR-02, FR-03, FR-16, FR-19; bonus 1C).

Course keeps the rules (code format, credits, cycles); this class only reads
and writes the courses table.
"""
from sqlalchemy import or_

from src.app.extensions import db
from src.app.models.course import Course
from src.app.repositories.base_repository import BaseRepository


class CourseRepository(BaseRepository):

    @staticmethod
    def find(course_id):
        """The course with this id, or None."""
        return db.session.get(Course, course_id) if course_id is not None else None

    @staticmethod
    def find_by_code(code):
        """The course with this exact (already normalized) code, or None."""
        return Course.query.filter_by(code=code).first()

    @staticmethod
    def count():
        return Course.query.count()

    @staticmethod
    def all():
        """Every course, sorted by code."""
        return Course.query.order_by(Course.code).all()

    @staticmethod
    def search(keyword=None, department=None, credits=None):
        """FR-01 / FR-02: a query of matching courses (code or title, any case), sorted by code."""
        query = Course.query
        keyword = (keyword or "").strip()
        if keyword:
            pattern = f"%{keyword}%"
            compact = f"%{keyword.replace(' ', '')}%"  # codes typed without the space, e.g. "CSAI203"
            query = query.filter(or_(
                Course.code.ilike(pattern),
                db.func.replace(Course.code, " ", "").ilike(compact),
                Course.title.ilike(pattern),
            ))
        if department:
            query = query.filter(Course.department == department)
        if credits is not None:
            query = query.filter(Course.credits == credits)
        return query.order_by(Course.code)

    @staticmethod
    def departments():
        rows = db.session.query(Course.department).distinct().order_by(Course.department)
        return [row[0] for row in rows]

    @staticmethod
    def credit_values():
        rows = db.session.query(Course.credits).distinct().order_by(Course.credits)
        return [row[0] for row in rows]

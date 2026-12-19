"""SectionRepository: course-section queries (FR-05, FR-12, FR-17, FR-25; bonus 1C)."""
from src.app.extensions import db
from src.app.models.course import Course
from src.app.models.course_section import CourseSection
from src.app.repositories.base_repository import BaseRepository


class SectionRepository(BaseRepository):

    @staticmethod
    def find(section_id):
        """The section with this id, or None."""
        return db.session.get(CourseSection, section_id) if section_id is not None else None

    @staticmethod
    def list_for(term_id=None, course_id=None):
        """Sections, optionally of one term and/or one course, sorted by course code."""
        query = CourseSection.query.join(CourseSection.course)
        if term_id is not None:
            query = query.filter(CourseSection.term_id == term_id)
        if course_id is not None:
            query = query.filter(CourseSection.course_id == course_id)
        return query.order_by(Course.code, CourseSection.section_code).all()

    @staticmethod
    def in_term(term_id):
        """Every section of a term (the "Add a section" picker, FR-05)."""
        return SectionRepository.list_for(term_id=term_id)

    @staticmethod
    def find_by_code(course_id, term_id, section_code):
        """The section of this course with this code in this term, or None (FR-25)."""
        return CourseSection.query.filter_by(
            course_id=course_id, term_id=term_id, section_code=section_code
        ).first()

    @staticmethod
    def code_taken(course_id, term_id, section_code, excluding_id=None):
        """True if the course already has this section code in this term (FR-17)."""
        query = CourseSection.query.filter_by(course_id=course_id, term_id=term_id, section_code=section_code)
        if excluding_id is not None:
            query = query.filter(CourseSection.id != excluding_id)
        return db.session.query(query.exists()).scalar()

    @staticmethod
    def plans_using(section_id):
        """How many student plans contain this section (blocks a delete, FR-17)."""
        table = db.metadata.tables.get("planned_sections")
        if table is None or section_id is None:
            return 0
        return db.session.query(db.func.count()).select_from(table).filter(
            table.c.section_id == section_id
        ).scalar()

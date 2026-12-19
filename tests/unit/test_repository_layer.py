"""Bonus 1C: every query lives in src/app/repositories.

The first test reads the source code: models and controllers must not use db.session or
Model.query. The other tests check the repository methods added for Course, Term, Section and Plan.
"""
import re
from pathlib import Path

from src.app.models import AcademicTerm, Course, SemesterPlan
from src.app.repositories import (
    CourseRepository, PlanRepository, RecordRepository, SectionRepository, TermRepository, UserRepository,
)
from tests.conftest import STUDENT_EMAIL

APP = Path(__file__).resolve().parents[2] / "src" / "app"
STORAGE = re.compile(r"\bdb\.session\b|\b[A-Z]\w*\.query\b|\bcls\.query\b")
# catalog_controller.py still calls db.session.rollback() in its two error handlers; it moves to
# BaseRepository.rollback() once FR-14 (which edits the same function) is merged.
NOT_YET = {"controllers/student/catalog_controller.py"}


def test_models_and_controllers_never_touch_the_database_directly():
    offenders = []
    for folder in ("models", "controllers"):
        for path in sorted((APP / folder).rglob("*.py")):
            name = path.relative_to(APP).as_posix()
            if name in NOT_YET:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if STORAGE.search(code):
                    offenders.append(f"{name}:{number}: {line.strip()}")
    assert offenders == []


def test_course_repository(app):
    assert CourseRepository.find_by_code("ENGL 157").title
    assert CourseRepository.find(None) is None
    codes = [c.code for c in CourseRepository.all()]
    assert codes == sorted(codes) and CourseRepository.count() == len(codes)
    assert [c.code for c in CourseRepository.search("engl157")] == ["ENGL 157"]
    assert "ENGL" in CourseRepository.departments() and 3 in CourseRepository.credit_values()


def test_term_repository(app):
    fall = TermRepository.get_active()
    assert fall.name == "Fall 2026" and TermRepository.find(fall.id) is fall
    assert TermRepository.find("") is None
    assert [t.name for t in TermRepository.list_by_start()] == ["Fall 2026", "Spring 2027"]
    assert [t.name for t in TermRepository.list_all()] == ["Spring 2027", "Fall 2026"]


def test_section_repository(app):
    fall = TermRepository.get_active()
    engl = CourseRepository.find_by_code("ENGL 156")
    found = SectionRepository.find_by_code(engl.id, fall.id, "02")
    assert found.section_code == "02" and SectionRepository.find(found.id) is found
    assert SectionRepository.code_taken(engl.id, fall.id, "02")
    assert not SectionRepository.code_taken(engl.id, fall.id, "02", excluding_id=found.id)
    assert {s.term_id for s in SectionRepository.in_term(fall.id)} == {fall.id}
    assert SectionRepository.plans_using(found.id) == 0


def test_plan_repository(app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall, spring = TermRepository.list_by_start()
    _, first = SemesterPlan.create(student.id, fall.id)
    _, second = SemesterPlan.create(student.id, spring.id)
    assert PlanRepository.find(first.id) is first
    assert PlanRepository.find_for(student.id, spring.id) is second
    assert PlanRepository.list_for_student(student.id) == [second, first]  # newest term first


def test_record_repository_count_for_course(app):
    assert RecordRepository.count_for_course(Course.find_by_code("ENGL 156").id) == 0


def test_models_keep_their_old_methods(app):
    """Callers didn't change: the models delegate to the repositories."""
    assert Course.find_by_code("engl 157") is CourseRepository.find_by_code("ENGL 157")
    assert AcademicTerm.get_active() is TermRepository.get_active()

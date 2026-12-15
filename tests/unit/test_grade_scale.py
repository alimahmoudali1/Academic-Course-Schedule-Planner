"""FR-13 GradeScale model, GradeRepository and the seed (SRS v1.1, Appendix A)."""
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from src.app.extensions import db
from src.app.models.grade_scale import GRADING_SCALE, GradeScale
from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.models.results import MISSING, SATISFIED
from src.app.repositories import GradeRepository


@pytest.fixture
def scale(app):
    GradeRepository.seed()
    return GradeRepository.all()


def test_seed_matches_appendix_a(scale):
    stored = {g.grade_label: (g.grade_points, g.is_pass_fail) for g in scale}
    expected = {label: (Decimal(points), pf) for label, points, pf in GRADING_SCALE}
    assert stored == expected
    assert len(stored) == 12
    assert GradeRepository.find("B+").grade_points == Decimal("3.30")  # exact, not 3.2999...


def test_seed_can_run_twice(scale):
    GradeRepository.seed()
    assert len(GradeRepository.all()) == 12


def test_find_ignores_case_and_spaces(scale):
    assert GradeRepository.find(" b+ ").grade_label == "B+"
    assert GradeRepository.find("a-").grade_label == "A-"


@pytest.mark.parametrize("label", ["Z", "A+", "", "   ", None])
def test_find_unknown_or_empty_returns_none(scale, label):
    assert GradeRepository.find(label) is None


def test_all_lists_best_first_and_pass_fail_last(scale):
    assert [g.grade_label for g in scale] == [
        "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F", "P",
    ]


def test_pass_fail_grade(scale):
    p = GradeRepository.find("P")
    assert p.is_pass_fail is True
    assert p.grade_points == Decimal("0.00")
    assert GradeRepository.find("F").is_pass_fail is False


def test_grade_label_is_unique(scale):
    db.session.add(GradeScale(grade_label="A", grade_points=Decimal("4.00")))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    assert len(GradeRepository.all()) == 12


def test_prerequisite_checker_reads_real_grade_objects(scale):
    """FR-06 with real GradeScale rows: F does not count, P does."""
    math = SimpleNamespace(code="MATH 101")
    course = SimpleNamespace(code="CSAI 201", prerequisites=[math])
    failed = [SimpleNamespace(course=math, grade=GradeRepository.find("F"))]
    passed = [SimpleNamespace(course=math, grade=GradeRepository.find("P"))]
    assert PrerequisiteChecker.check(course, failed).status == MISSING
    assert PrerequisiteChecker.check(course, passed).status == SATISFIED

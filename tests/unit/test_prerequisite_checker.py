"""T4 - FR-06 prerequisite validation, tested with fake objects (no database)."""
from types import SimpleNamespace

from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.models.results import (
    MISSING,
    NONE_REQUIRED,
    SATISFIED,
    UNDETERMINED,
    PrereqResult,
)


def make_course(code, prerequisites=()):
    return SimpleNamespace(code=code, prerequisites=list(prerequisites))


def make_record(course, grade=None):
    return SimpleNamespace(course=course, grade=grade)


MATH = make_course("MATH 101")
CS = make_course("CSAI 101")
OTHER = make_course("PHYS 101")
DATA = make_course("CSAI 201", prerequisites=[MATH, CS])


def test_prerequisite_status_values():
    """T4 (Design v1.1): each of the four statuses in its basic case."""
    assert PrerequisiteChecker.check(MATH, []).status == NONE_REQUIRED
    assert PrerequisiteChecker.check(DATA, []).status == UNDETERMINED
    met = [make_record(MATH, "A"), make_record(CS, "B")]
    assert PrerequisiteChecker.check(DATA, met).status == SATISFIED
    assert PrerequisiteChecker.check(DATA, [make_record(MATH, "A")]).status == MISSING


def test_no_prerequisites_ignores_records():
    assert PrerequisiteChecker.check(MATH, None).status == NONE_REQUIRED
    assert PrerequisiteChecker.check(MATH, [make_record(OTHER, "F")]).status == NONE_REQUIRED


def test_record_without_grade_counts():
    records = [make_record(MATH), make_record(CS, "P")]
    assert PrerequisiteChecker.check(DATA, records).status == SATISFIED


def test_missing_lists_exactly_the_unmet_courses():
    result = PrerequisiteChecker.check(DATA, [make_record(CS, "C"), make_record(OTHER, "A")])
    assert result.status == MISSING
    assert result.missing == [MATH]


def test_grade_f_does_not_count():
    records = [make_record(MATH, "F"), make_record(CS, "A")]
    result = PrerequisiteChecker.check(DATA, records)
    assert result.status == MISSING
    assert result.missing == [MATH]


def test_only_failed_records_is_missing_not_undetermined():
    # The student did enter records, so the answer is MISSING, not UNDETERMINED.
    result = PrerequisiteChecker.check(DATA, [make_record(MATH, "F")])
    assert result.status == MISSING
    assert result.missing == [MATH, CS]


def test_retake_after_f_counts():
    records = [make_record(MATH, "F"), make_record(MATH, "C+"), make_record(CS)]
    assert PrerequisiteChecker.check(DATA, records).status == SATISFIED


def test_grade_scale_objects_are_read_by_label():
    a = SimpleNamespace(grade_label="A", grade_points=4.0, is_pass_fail=False)
    f = SimpleNamespace(grade_label="F", grade_points=0.0, is_pass_fail=False)
    result = PrerequisiteChecker.check(DATA, [make_record(MATH, a), make_record(CS, f)])
    assert result.status == MISSING
    assert result.missing == [CS]


def test_allows_add_only_when_none_required_or_satisfied():
    assert PrereqResult(NONE_REQUIRED).allows_add
    assert PrereqResult(SATISFIED).allows_add
    assert not PrereqResult(MISSING, [MATH]).allows_add
    assert not PrereqResult(UNDETERMINED).allows_add


# ----- FR-14: PrerequisiteChecker.progress ----------------------------------------

def test_progress_marks_each_prerequisite_met_or_missing():
    b, a = make_course("CSAI 201"), make_course("CSAI 103")
    course = make_course("CSAI 204", [b, a])
    progress = PrerequisiteChecker.progress(course, [make_record(a, "A"), make_record(b, "F")])

    assert progress.status == MISSING
    assert progress.items == [(a, True), (b, False)]  # sorted by code; F does not meet it


def test_progress_all_met_is_satisfied():
    a = make_course("CSAI 103")
    progress = PrerequisiteChecker.progress(make_course("CSAI 201", [a]), [make_record(a, "P")])
    assert (progress.status, progress.items) == (SATISFIED, [(a, True)])


def test_progress_without_records_cannot_be_checked():
    a = make_course("CSAI 103")
    progress = PrerequisiteChecker.progress(make_course("CSAI 201", [a]), [])
    assert (progress.status, progress.items) == (UNDETERMINED, [(a, None)])


def test_progress_no_prerequisites():
    progress = PrerequisiteChecker.progress(make_course("CSAI 111"), [])
    assert (progress.status, progress.items) == (NONE_REQUIRED, [])

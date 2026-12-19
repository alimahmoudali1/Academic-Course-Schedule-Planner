"""FR-10 GpaCalculator and its grading strategies (Design v1.1, Appendix C: T10).

Every expected value is built from GRADING_SCALE (SRS v1.1, Appendix A), never
typed by hand, so a change to the scale cannot hide behind a stale number.
"""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from src.app.models.gpa_calculator import (
    BAD_CREDITS,
    BAD_GRADE,
    FIX_ROWS,
    NO_GRADED_ROWS,
    GpaCalculator,
    GpaEntry,
    GradingStrategy,
    ScaleGradingStrategy,
)
from src.app.models.grade_scale import GRADING_SCALE
from src.app.repositories import GradeRepository

POINTS = {label: Decimal(points) for label, points, _ in GRADING_SCALE}
SCALE = [SimpleNamespace(grade_label=l, grade_points=Decimal(p), is_pass_fail=pf)
         for l, p, pf in GRADING_SCALE]


@pytest.fixture
def calculator():
    return GpaCalculator(ScaleGradingStrategy(SCALE))


def row(credits, grade, from_record=False):
    return GpaEntry(credits, grade, from_record=from_record)


def test_gpa_weighted_and_skips_pass_fail(calculator):
    """T10: known grades give the expected GPA; pass/fail grades are excluded."""
    result = calculator.calculate([row(3, "A"), row(4, "B+"), row(2, "P")])

    quality = POINTS["A"] * 3 + POINTS["B+"] * 4
    assert result.ok
    assert result.total_credits == 7  # P's 2 credits are not counted
    assert result.quality_points == quality.quantize(Decimal("0.01"))
    assert result.gpa == (quality / 7).quantize(Decimal("0.01"))
    assert result.errors_by_row == {}
    assert 2 not in result.points_by_row  # no points shown for the P row


def test_rounding_is_half_up(calculator):
    """The UI_Screens example: 29.00 / 8 = 3.625 -> 3.63 (banker's rounding would give 3.62)."""
    result = calculator.calculate([row(3, "B+"), row(2, "A"), row(3, "A-")])

    assert (POINTS["B+"] * 3 + POINTS["A"] * 2 + POINTS["A-"] * 3) / 8 == Decimal("3.625")
    assert result.gpa == Decimal("3.63")
    assert result.quality_points == Decimal("29.00")
    assert result.points_by_row == {0: Decimal("9.90"), 1: Decimal("8.00"), 2: Decimal("11.10")}


@pytest.mark.parametrize("credits", [0, -1, "0", "-1", "x", "2.5", "", None, True])
def test_invalid_credits_mark_the_row(calculator, credits):
    result = calculator.calculate([row(3, "A"), row(credits, "B")])

    assert result.gpa is None
    assert result.errors_by_row == {1: [BAD_CREDITS]}
    assert result.message == FIX_ROWS


@pytest.mark.parametrize("grade", ["Z", "A+", ""])
def test_unknown_grade_marks_the_row(calculator, grade):
    result = calculator.calculate([row("3", grade), row(3, "A")])

    assert result.gpa is None
    assert result.errors_by_row == {0: [BAD_GRADE]}


def test_every_bad_row_is_marked_not_only_the_first(calculator):
    result = calculator.calculate([row("x", "A"), row(3, "B"), row(0, "Q")])

    assert result.errors_by_row == {0: [BAD_CREDITS], 2: [BAD_CREDITS, BAD_GRADE]}


def test_text_credits_and_lowercase_grade_are_accepted(calculator):
    result = calculator.calculate([row(" 3 ", " b+ ")])
    assert result.gpa == POINTS["B+"]


def test_no_graded_rows_gives_no_gpa(calculator):
    """Only pass/fail, ungraded records and empty what-if rows: nothing to average."""
    result = calculator.calculate([row(2, "P"), row(3, None, from_record=True), row("", "")])

    assert result.gpa is None
    assert result.message == NO_GRADED_ROWS
    assert result.errors_by_row == {}


def test_empty_list_gives_no_gpa(calculator):
    assert calculator.calculate([]).message == NO_GRADED_ROWS


def test_half_filled_what_if_row_is_an_error(calculator):
    """Credits without a grade is a mistake, unlike a record that has no grade yet."""
    result = calculator.calculate([row(3, "A"), row(3, "")])
    assert result.errors_by_row == {1: [BAD_GRADE]}


def test_entry_from_record():
    record = SimpleNamespace(course=SimpleNamespace(code="CSAI 111", credits=3),
                             grade=SimpleNamespace(grade_label="B+"))
    entry = GpaEntry.from_record(record)
    assert (entry.credits, entry.grade, entry.label, entry.from_record) == (3, "B+", "CSAI 111", True)

    record.grade = None
    assert GpaEntry.from_record(record).grade is None


def test_gpa_with_a_fake_strategy():
    """Strategy pattern: the same calculator with a different grading system."""

    class PassFailOnly(GradingStrategy):
        def is_known(self, label):
            return label in ("A", "F")

        def points_for(self, label):
            return Decimal("5") if label == "A" else Decimal("0")

    result = GpaCalculator(PassFailOnly()).calculate([row(2, "A"), row(2, "F")])
    assert result.gpa == Decimal("2.50")


def test_scale_strategy_reads_grade_repository(app):
    """The real grading_scale table gives the same answers as GRADING_SCALE."""
    strategy = ScaleGradingStrategy(GradeRepository.all())
    for label, points, pass_fail in GRADING_SCALE:
        assert strategy.is_known(label)
        assert strategy.points_for(label) == (None if pass_fail else Decimal(points))
    assert not strategy.is_known("Z")


def test_unrounded_gpa_for_the_formula_card(calculator):
    assert calculator.calculate([row(3, "B+"), row(2, "A"), row(3, "A-")]).unrounded_gpa == Decimal("3.625")
    assert calculator.calculate([row(0, "A")]).unrounded_gpa is None  # no GPA, nothing to show

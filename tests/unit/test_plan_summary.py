"""FR-20 plan summary (PlanSummary, build_summary), tested with fake objects (no database)."""
from types import SimpleNamespace

from src.app.models.plan_summary import build_summary
from src.app.models.results import PlanSummary


def fake_plan(sections, credits, conflicts):
    """Only what build_summary reads: the term and the plan's FR-09 / FR-07 methods."""
    return SimpleNamespace(
        term=SimpleNamespace(name="Fall 2026"),
        ordered_sections=lambda: sections,
        total_credits=lambda: credits,
        find_all_conflicts=lambda: conflicts,
    )


def test_build_summary_collects_term_sections_credits_and_conflicts():
    sections = ["CSAI 151-01", "MATH 104-01"]
    clash = SimpleNamespace(day="Mon")
    plan = fake_plan(sections, 6, [clash])

    summary = build_summary(plan)

    assert summary.term is plan.term
    assert summary.sections == sections
    assert summary.total_credits == 6
    assert summary.conflicts == [clash]
    assert not summary.is_empty() and summary.has_conflicts()


def test_summary_of_an_empty_plan():
    summary = build_summary(fake_plan([], 0, []))

    assert summary.is_empty()
    assert summary.total_credits == 0
    assert not summary.has_conflicts()


def test_plan_summary_defaults_are_empty():
    summary = PlanSummary(term=None)
    assert summary.is_empty() and not summary.has_conflicts() and summary.total_credits == 0

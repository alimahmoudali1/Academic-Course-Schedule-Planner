"""FR-20 Generate semester plan summary: build_summary(plan) (Design v1.1, SD-4).

A pure function: it reads the plan it is given and returns a PlanSummary. It runs no
query and changes nothing. Credits (FR-09) and conflicts (FR-07) come from the plan's
own methods, so each rule stays in one place.
"""
from src.app.models.results import PlanSummary


def build_summary(plan):
    """FR-20: term, the sections in course-code order, total credits and conflicts."""
    return PlanSummary(
        term=plan.term,
        sections=plan.ordered_sections(),
        total_credits=plan.total_credits(),
        conflicts=plan.find_all_conflicts(),
    )

"""FR-07: detect timetable conflicts between course sections.

The overlap rule lives here only (Design v1.1, "one rule, one place").
SemesterPlan calls these functions; they use duck typing, so they work with the
SQLAlchemy models and with simple fake objects in unit tests:

    section.id, section.sessions
    session.day_of_week ("Sat", "Sun", ...), session.start_time, session.end_time
"""
from src.app.models.results import Conflict


def sessions_overlap(a, b):
    """True when two sessions are on the same day and each starts before the other ends.

    Touching sessions do not conflict: one ending at 10:00 and one starting
    at 10:00 is allowed (strict <).
    """
    return (
        a.day_of_week == b.day_of_week
        and a.start_time < b.end_time
        and b.start_time < a.end_time
    )


def _same_section(a, b):
    """The same object, or two objects with the same saved id."""
    return a is b or (a.id is not None and a.id == b.id)


def _conflicts_between(section_a, section_b):
    """One Conflict for every overlapping pair of sessions of two sections."""
    conflicts = []
    for session_a in section_a.sessions:
        for session_b in section_b.sessions:
            if sessions_overlap(session_a, session_b):
                conflicts.append(
                    Conflict(
                        section_a=section_a,
                        section_b=section_b,
                        day=session_a.day_of_week,
                        start=max(session_a.start_time, session_b.start_time),
                        end=min(session_a.end_time, session_b.end_time),
                    )
                )
    return conflicts


def find_conflicts(candidate, plan_sections, excluding=None):
    """Conflicts between `candidate` and the sections already in a plan.

    - excluding: id of a plan section to ignore (the one being replaced, FR-12).
    - the candidate itself is skipped if it is already in plan_sections.
    Returns an empty list when nothing overlaps.
    """
    conflicts = []
    for section in plan_sections or []:
        if excluding is not None and section.id == excluding:
            continue
        if _same_section(section, candidate):
            continue
        conflicts.extend(_conflicts_between(candidate, section))
    return conflicts


def find_all_conflicts(sections):
    """Every conflicting pair inside a saved plan, each pair reported once (FR-08, FR-20)."""
    sections = list(sections or [])
    conflicts = []
    for i, section_a in enumerate(sections):
        for section_b in sections[i + 1:]:  # only later sections, so (A, B) never repeats as (B, A)
            if _same_section(section_a, section_b):
                continue
            conflicts.extend(_conflicts_between(section_a, section_b))
    return conflicts

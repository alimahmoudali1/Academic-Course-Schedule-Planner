"""FR-07 timetable conflict detection, tested with fake objects (no database)."""
from datetime import time
from types import SimpleNamespace

from src.app.models.conflicts import find_all_conflicts, find_conflicts, sessions_overlap


def make_session(day, start, end):
    return SimpleNamespace(day_of_week=day, start_time=time(*start), end_time=time(*end))


def make_section(section_id, *sessions):
    return SimpleNamespace(id=section_id, sessions=list(sessions))


# ----- sessions_overlap ------------------------------------------------------

def test_same_day_overlap_conflicts():
    a = make_session("Sun", (9, 0), (10, 30))
    b = make_session("Sun", (10, 0), (11, 0))
    assert sessions_overlap(a, b)
    assert sessions_overlap(b, a)


def test_touching_times_do_not_conflict():
    a = make_session("Sun", (9, 0), (10, 0))
    b = make_session("Sun", (10, 0), (11, 0))
    assert not sessions_overlap(a, b)
    assert not sessions_overlap(b, a)


def test_different_days_do_not_conflict():
    a = make_session("Sun", (9, 0), (10, 30))
    b = make_session("Mon", (9, 0), (10, 30))
    assert not sessions_overlap(a, b)


def test_session_inside_another_conflicts():
    outer = make_session("Tue", (8, 0), (12, 0))
    inner = make_session("Tue", (9, 0), (10, 0))
    assert sessions_overlap(outer, inner)
    assert sessions_overlap(inner, outer)


# ----- find_conflicts --------------------------------------------------------

def test_find_conflicts_reports_day_and_overlap_window():
    plan_section = make_section(1, make_session("Sun", (9, 0), (10, 30)))
    candidate = make_section(2, make_session("Sun", (10, 0), (11, 30)))
    conflicts = find_conflicts(candidate, [plan_section])
    assert len(conflicts) == 1
    c = conflicts[0]
    assert c.section_a is candidate and c.section_b is plan_section
    assert (c.day, c.start, c.end) == ("Sun", time(10, 0), time(10, 30))


def test_find_conflicts_empty_plan():
    candidate = make_section(1, make_session("Sun", (9, 0), (10, 0)))
    assert find_conflicts(candidate, []) == []
    assert find_conflicts(candidate, None) == []


def test_find_conflicts_no_overlap_returns_empty_list():
    plan = [make_section(1, make_session("Sun", (9, 0), (10, 0)))]
    candidate = make_section(2, make_session("Sun", (10, 0), (11, 0)))
    assert find_conflicts(candidate, plan) == []


def test_find_conflicts_one_per_overlapping_session_pair():
    plan_section = make_section(
        1, make_session("Sun", (9, 0), (10, 0)), make_session("Tue", (9, 0), (10, 0))
    )
    candidate = make_section(
        2, make_session("Sun", (9, 30), (10, 30)), make_session("Tue", (8, 0), (9, 30))
    )
    days = [c.day for c in find_conflicts(candidate, [plan_section])]
    assert days == ["Sun", "Tue"]


def test_excluding_ignores_the_replaced_section():
    old = make_section(1, make_session("Mon", (9, 0), (10, 0)))
    other = make_section(2, make_session("Wed", (9, 0), (10, 0)))
    replacement = make_section(3, make_session("Mon", (9, 0), (10, 0)))
    assert find_conflicts(replacement, [old, other], excluding=1) == []
    assert len(find_conflicts(replacement, [old, other])) == 1


def test_candidate_already_in_plan_is_skipped():
    section = make_section(1, make_session("Mon", (9, 0), (10, 0)))
    assert find_conflicts(section, [section]) == []


# ----- find_all_conflicts ----------------------------------------------------

def test_find_all_conflicts_reports_each_pair_once():
    a = make_section(1, make_session("Sun", (9, 0), (10, 30)))
    b = make_section(2, make_session("Sun", (10, 0), (11, 0)))
    c = make_section(3, make_session("Sun", (10, 15), (12, 0)))
    d = make_section(4, make_session("Mon", (10, 0), (11, 0)))
    pairs = [(x.section_a.id, x.section_b.id) for x in find_all_conflicts([a, b, c, d])]
    assert sorted(pairs) == [(1, 2), (1, 3), (2, 3)]


def test_find_all_conflicts_empty_or_clean_plan():
    assert find_all_conflicts([]) == []
    a = make_section(1, make_session("Sun", (9, 0), (10, 0)))
    b = make_section(2, make_session("Sun", (10, 0), (11, 0)))
    assert find_all_conflicts([a, b]) == []

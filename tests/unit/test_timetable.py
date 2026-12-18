"""FR-08 weekly timetable (build_timetable), tested with fake objects (no database)."""
from datetime import time
from types import SimpleNamespace

from src.app.models.schedule_session import DAY_ORDER
from src.app.models.timetable import build_timetable


def make_session(day, start, end, session_type="Lecture", room="Hall 1"):
    return SimpleNamespace(day_of_week=day, start_time=time(*start), end_time=time(*end),
                           session_type=session_type, room=room)


def make_section(section_id, code, *sessions, section_code="01"):
    return SimpleNamespace(id=section_id, section_code=section_code,
                           course=SimpleNamespace(code=code), sessions=list(sessions))


# ----- T7 -------------------------------------------------------------------------

def test_timetable_groups_sessions_by_day():
    oop = make_section(1, "CSAI 151",
                       make_session("Wed", (11, 0), (13, 0), "Lab"),
                       make_session("Mon", (9, 0), (11, 0)))
    algebra = make_section(2, "MATH 104",
                           make_session("Mon", (8, 0), (9, 0)),
                           make_session("Wed", (13, 0), (15, 0), "Tutorial"))

    days = build_timetable([oop, algebra])["days"]

    assert list(days) == DAY_ORDER  # Sat -> Fri
    assert [(b.label, b.session.start_time) for b in days["Mon"]] == [
        ("MATH 104-01", time(8, 0)), ("CSAI 151-01", time(9, 0))]  # sorted by start time
    assert [(b.label, b.session.session_type) for b in days["Wed"]] == [
        ("CSAI 151-01", "Lab"), ("MATH 104-01", "Tutorial")]
    assert all(days[day] == [] for day in ("Sat", "Sun", "Tue", "Thu", "Fri"))


# ----- grid range -----------------------------------------------------------------

def test_grid_covers_earliest_start_to_latest_end():
    section = make_section(1, "CSAI 203",
                           make_session("Sun", (9, 30), (11, 0)),
                           make_session("Tue", (15, 0), (16, 15)))

    timetable = build_timetable([section])

    assert timetable["hours"] == list(range(9, 18))  # 09:30 rounds down, 16:15 rounds up
    assert timetable["rows"] == 8 * 4                 # 8 hours of 15-minute rows
    [sun] = timetable["days"]["Sun"]
    assert (sun.row_start, sun.row_span) == (3, 6)    # starts 30 min in, lasts 90 min
    [tue] = timetable["days"]["Tue"]
    assert (tue.row_start, tue.row_span) == (25, 5)


def test_each_course_gets_one_colour_and_a_legend_entry():
    a = make_section(1, "MATH 103", make_session("Sun", (9, 0), (10, 0)),
                     make_session("Tue", (9, 0), (10, 0)))
    b = make_section(2, "CSAI 151", make_session("Mon", (9, 0), (10, 0)))

    timetable = build_timetable([a, b])

    assert timetable["courses"] == [("CSAI 151", 0), ("MATH 103", 1)]
    assert {block.color for block in timetable["days"]["Sun"] + timetable["days"]["Tue"]} == {1}


# ----- conflicts ------------------------------------------------------------------

def test_conflicting_sessions_name_the_clashing_course():
    a = make_section(1, "CSAI 151", make_session("Mon", (9, 0), (11, 0)),
                     make_session("Wed", (9, 0), (10, 0)))
    b = make_section(2, "MATH 104", make_session("Mon", (10, 0), (12, 0)))

    timetable = build_timetable([a, b])

    assert len(timetable["conflicts"]) == 1
    mon = {block.label: block for block in timetable["days"]["Mon"]}
    assert mon["CSAI 151-01"].clashes_with == ["MATH 104-01"]
    assert mon["MATH 104-01"].clashes_with == ["CSAI 151-01"]
    [wed] = timetable["days"]["Wed"]
    assert not wed.in_conflict  # the other session of the same section is fine


def test_overlapping_sessions_are_drawn_side_by_side():
    english = make_section(1, "ENGL 156", make_session("Sun", (9, 0), (11, 0)))
    lab = make_section(2, "CSAI 111", make_session("Sun", (10, 0), (12, 0)), section_code="99")
    se = make_section(3, "CSAI 203", make_session("Sun", (11, 0), (13, 0)))
    calculus = make_section(4, "MATH 103", make_session("Sun", (11, 0), (13, 0)),
                            make_session("Sun", (14, 0), (15, 0)))

    sun = build_timetable([english, lab, se, calculus])["days"]["Sun"]

    lanes = {(b.label, b.session.start_time.hour): (b.lane, b.lanes) for b in sun}
    assert lanes == {
        ("ENGL 156-01", 9): (0, 3),
        ("CSAI 111-99", 10): (1, 3),
        ("CSAI 203-01", 11): (0, 3),   # lane 0 is free again at 11:00
        ("MATH 103-01", 11): (2, 3),   # lanes 0 and 1 are busy: a third lane
        ("MATH 103-01", 14): (0, 1),   # nothing else at 14:00: full width
    }


def test_no_conflicts_when_sessions_only_touch():
    a = make_section(1, "CSAI 151", make_session("Mon", (9, 0), (10, 0)))
    b = make_section(2, "MATH 104", make_session("Mon", (10, 0), (11, 0)))

    timetable = build_timetable([a, b])

    assert timetable["conflicts"] == []
    assert not any(block.in_conflict for block in timetable["days"]["Mon"])


# ----- empty plan -----------------------------------------------------------------

def test_empty_plan_gives_an_empty_grid():
    timetable = build_timetable([])

    assert timetable["is_empty"]
    assert timetable["hours"] == [] and timetable["rows"] == 0
    assert all(blocks == [] for blocks in timetable["days"].values())

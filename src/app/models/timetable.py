"""FR-08 Display weekly timetable: build_timetable(sections) (Design v1.1, TimetableView).

A pure function: it only reads the sections and sessions it is given and never queries
the database, so unit tests can pass simple fake objects (like test_conflicts.py).
It uses duck typing:

    section.id, section.section_code, section.course.code, section.sessions
    session.day_of_week ("Sat", "Sun", ...), session.start_time, session.end_time

The overlap rule is not repeated here: conflicts come from find_all_conflicts (FR-07).
"""
from dataclasses import dataclass, field

from src.app.models.conflicts import find_all_conflicts
from src.app.models.schedule_session import DAY_ORDER

SLOT_MINUTES = 15   # one grid row is 15 minutes
PALETTE_SIZE = 6    # course colours .tt-color-0 .. .tt-color-5 in style.css


@dataclass
class TimetableBlock:
    """One session drawn on the grid."""

    section: object
    session: object
    color: int                  # colour index of the course
    row_start: int              # first grid row (1 = the first 15 minutes of the grid)
    row_span: int               # number of 15-minute rows it covers
    clashes_with: list = field(default_factory=list)  # labels of the sections it overlaps
    lane: int = 0               # position side by side when sessions overlap (0 = left)
    lanes: int = 1              # how many sessions share the width at that time

    @property
    def label(self):
        return _label(self.section)

    @property
    def in_conflict(self):
        return bool(self.clashes_with)


def _label(section):
    """e.g. "CSAI 203-01" (same text as CourseSection.label)."""
    return f"{section.course.code}-{section.section_code}"


def _minutes(t):
    return t.hour * 60 + t.minute


def _same_section(a, b):
    return a is b or (a.id is not None and a.id == b.id)


def _clashes(section, session, conflicts):
    """Labels of the other sections whose overlap falls inside this session."""
    labels = []
    for c in conflicts:
        if c.day != session.day_of_week:
            continue
        if not (c.start < session.end_time and session.start_time < c.end):
            continue  # this conflict is about another session of the same section
        if _same_section(c.section_a, section):
            other = c.section_b
        elif _same_section(c.section_b, section):
            other = c.section_a
        else:
            continue
        if _label(other) not in labels:
            labels.append(_label(other))
    return labels


def _assign_lanes(blocks):
    """Put overlapping blocks of one day side by side, so none hides another.

    `blocks` is sorted by start time. A group is a run of blocks that overlap each other
    in a chain; inside it each block takes the first lane that is free at its start, and
    every block of the group gets the group's lane count (all of them have the same width).
    """
    group = []       # blocks of the current group
    lane_ends = []   # lane_ends[i] = when lane i becomes free again
    for block in blocks:
        start, end = block.session.start_time, block.session.end_time
        if group and start >= max(lane_ends):  # nothing still running: close the group
            for member in group:
                member.lanes = len(lane_ends)
            group, lane_ends = [], []
        free = [i for i, lane_end in enumerate(lane_ends) if lane_end <= start]
        if free:
            block.lane = free[0]
            lane_ends[free[0]] = end
        else:
            block.lane = len(lane_ends)
            lane_ends.append(end)
        group.append(block)
    for member in group:
        member.lanes = len(lane_ends)


def build_timetable(sections):
    """FR-08: the weekly grid of a plan.

    Returns a dict:
        days       {"Sat": [TimetableBlock, ...], ..., "Fri": [...]} in DAY_ORDER,
                   each day's blocks sorted by start time
        hours      hour labels on the left, from the earliest start to the latest end
        rows       number of 15-minute rows in the grid (0 for an empty plan)
        courses    [(course code, colour index), ...] for the legend, sorted by code
        conflicts  every conflicting pair (find_all_conflicts)
        is_empty   True when there is no session to show
    """
    sections = list(sections or [])
    sessions = [(section, session) for section in sections for session in section.sessions]
    conflicts = find_all_conflicts(sections)
    days = {day: [] for day in DAY_ORDER}

    if not sessions:
        return {"days": days, "hours": [], "rows": 0, "courses": [],
                "conflicts": conflicts, "is_empty": True}

    # The grid covers the earliest start to the latest end, on whole hours.
    first_hour = min(_minutes(s.start_time) for _, s in sessions) // 60
    last_hour = -(-max(_minutes(s.end_time) for _, s in sessions) // 60)  # round up
    grid_start = first_hour * 60

    codes = sorted({section.course.code for section in sections})
    colors = {code: i % PALETTE_SIZE for i, code in enumerate(codes)}

    for section, session in sessions:
        if session.day_of_week not in days:
            continue  # an unknown day can't be placed on the grid
        start = _minutes(session.start_time)
        days[session.day_of_week].append(TimetableBlock(
            section=section,
            session=session,
            color=colors[section.course.code],
            row_start=(start - grid_start) // SLOT_MINUTES + 1,
            row_span=max(1, (_minutes(session.end_time) - start) // SLOT_MINUTES),
            clashes_with=_clashes(section, session, conflicts),
        ))

    for blocks in days.values():
        blocks.sort(key=lambda b: (b.session.start_time, _label(b.section)))
        _assign_lanes(blocks)

    return {
        "days": days,
        "hours": list(range(first_hour, last_hour + 1)),
        "rows": (last_hour - first_hour) * 60 // SLOT_MINUTES,
        "courses": [(code, colors[code]) for code in codes],
        "conflicts": conflicts,
        "is_empty": False,
    }

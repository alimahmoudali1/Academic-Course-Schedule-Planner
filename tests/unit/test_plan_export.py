"""FR-22 Export a semester plan (bonus): PlanExporter on the seeded Fall 2026 catalog.

Fall 2026 runs Sat 19 Sep 2026 to Thu 14 Jan 2027. ENGL 156-01: Sun 09:00-11:00 in R 101.
MATH 103-01: Sun 11:00-13:00 (Hall 1) and Tue 09:00-11:00 (R 105).
"""
import csv
import io
from datetime import date, datetime, timezone

import pytest

from src.app.models import AcademicTerm, Course, CourseSection, SemesterPlan
from src.app.models.plan_export import CSV_HEADER, PlanExporter, first_meeting
from src.app.repositories import UserRepository
from tests.conftest import STUDENT_EMAIL


def seeded(code, section="01"):
    return (CourseSection.query.join(CourseSection.course)
            .filter(Course.code == code, CourseSection.section_code == section).one())


@pytest.fixture
def plan(app):
    student = UserRepository.find_by_email(STUDENT_EMAIL)
    fall = AcademicTerm.query.filter_by(name="Fall 2026").one()
    _, plan = SemesterPlan.create(student.id, fall.id)
    assert plan.add_section(seeded("ENGL 156"), []).ok
    assert plan.add_section(seeded("MATH 103"), []).ok
    return plan


def events(ics):
    return [block for block in ics.split("BEGIN:VEVENT")[1:]]


def test_ics_export_has_one_weekly_event_per_session(plan):
    """T15: 3 sessions -> 3 weekly events from the term's first matching day until its end date."""
    ics = PlanExporter.to_ics(plan, now=datetime(2026, 12, 19, tzinfo=timezone.utc))
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    found = events(ics)
    assert len(found) == 3
    first = found[0]
    assert "DTSTART;TZID=Africa/Cairo:20260920T090000" in first   # first Sunday on/after Sat 19 Sep
    assert "DTEND;TZID=Africa/Cairo:20260920T110000" in first
    assert "RRULE:FREQ=WEEKLY;BYDAY=SU;UNTIL=20270114T215959Z" in first  # 23:59:59 Cairo on 14 Jan
    assert "SUMMARY:ENGL 156 Lecture (Sec 01)" in first and "LOCATION:R 101" in first
    assert "DTSTART;TZID=Africa/Cairo:20260922T090000" in found[2]   # MATH tutorial, first Tuesday


def test_csv_export_has_one_row_per_session(plan):
    rows = list(csv.reader(io.StringIO(PlanExporter.to_csv(plan))))
    assert rows[0] == CSV_HEADER
    assert rows[1:] == [
        ["ENGL 156", "English 1", "01", "Lecture", "Sun", "09:00", "11:00", "R 101", "2"],
        ["MATH 103", seeded("MATH 103").course.title, "01", "Lecture", "Sun", "11:00", "13:00", "Hall 1", "3"],
        ["MATH 103", seeded("MATH 103").course.title, "01", "Tutorial", "Tue", "09:00", "11:00", "R 105", "3"],
    ]


@pytest.mark.parametrize("start, day, expected", [
    (date(2026, 9, 19), "Sat", date(2026, 9, 19)),   # same day
    (date(2026, 9, 19), "Fri", date(2026, 9, 25)),   # 6 days later
    (date(2026, 9, 19), "Sun", date(2026, 9, 20)),
])
def test_first_meeting_is_on_or_after_the_term_start(start, day, expected):
    assert first_meeting(start, day) == expected


def test_text_is_escaped_in_the_calendar(plan):
    plan.sections[0].course.title = "Reading, writing; and more"
    assert "DESCRIPTION:Reading\\, writing\\; and more" in PlanExporter.to_ics(plan)


def test_file_name(plan):
    assert PlanExporter.file_name(plan, "ics") == "plan-fall-2026.ics"

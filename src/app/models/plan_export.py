"""FR-22 Export a semester plan: CSV and iCalendar (.ics) text built from a plan (Ahmed Osama SW).

PlanExporter only reads the plan and builds text; it never changes data and runs no query.
The controller sends the text as a file download.

    CSV : one row per planned session (code, title, section, type, day, start, end, room, credits)
    ICS : one weekly event per session, from the first matching weekday on or after the term's
          start date until the term's end date, in the university's local time (Africa/Cairo).
"""
import csv
import io
from datetime import datetime, timedelta, timezone

TIMEZONE = "Africa/Cairo"
CAIRO_OFFSET = timedelta(hours=2)  # Cairo standard time, used only to write UNTIL in UTC
CSV_HEADER = ["Course code", "Title", "Section", "Type", "Day", "Start", "End", "Room", "Credits"]
NOTHING_TO_EXPORT = "Add courses before exporting."

# Python's weekday(): Monday = 0 ... Sunday = 6
_WEEKDAY = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
_ICS_DAY = {"Mon": "MO", "Tue": "TU", "Wed": "WE", "Thu": "TH", "Fri": "FR", "Sat": "SA", "Sun": "SU"}

def _rows(plan):
    """(section, session) pairs in a stable order: course code, section, day, start time."""
    for section in plan.ordered_sections():
        for session in section.ordered_sessions:
            yield section, session

def first_meeting(term_start, day):
    """The first date on or after the term's start date that falls on `day` ("Sun", ...)."""
    return term_start + timedelta(days=(_WEEKDAY[day] - term_start.weekday()) % 7)

def _escape(text):
    """iCalendar text values escape backslashes, commas, semicolons and new lines (RFC 5545)."""
    return (str(text or "").replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))

class PlanExporter:

    @staticmethod
    def file_name(plan, extension):
        """e.g. plan-fall-2026.ics"""
        return f"plan-{plan.term.name.lower().replace(' ', '-')}.{extension}"

    @staticmethod
    def to_csv(plan):
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\r\n")
        writer.writerow(CSV_HEADER)
        for section, session in _rows(plan):
            writer.writerow([
                section.course.code, section.course.title, section.section_code,
                session.session_type, session.day_of_week,
                f"{session.start_time:%H:%M}", f"{session.end_time:%H:%M}",
                session.room or "", section.course.credits,
            ])
        return out.getvalue()

    @staticmethod
    def to_ics(plan, now=None):
        now = now or datetime.now(timezone.utc)
        term = plan.term
        # UNTIL is the end of the term's last day, Cairo time, written in UTC as RFC 5545 requires.
        until = datetime.combine(term.end_date, datetime.max.time().replace(microsecond=0)) - CAIRO_OFFSET
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//CSAI 203//Academic Course and Schedule Planner//EN",
            "CALSCALE:GREGORIAN",
            f"X-WR-CALNAME:{_escape('Plan ' + term.name)}",
            f"X-WR-TIMEZONE:{TIMEZONE}",
        ]
        for section, session in _rows(plan):
            day = first_meeting(term.start_date, session.day_of_week)
            start = datetime.combine(day, session.start_time)
            end = datetime.combine(day, session.end_time)
            lines += [
                "BEGIN:VEVENT",
                f"UID:plan{plan.id}-section{section.id}-session{session.id}@academic-planner",
                f"DTSTAMP:{now:%Y%m%dT%H%M%SZ}",
                f"DTSTART;TZID={TIMEZONE}:{start:%Y%m%dT%H%M%S}",
                f"DTEND;TZID={TIMEZONE}:{end:%Y%m%dT%H%M%S}",
                f"RRULE:FREQ=WEEKLY;BYDAY={_ICS_DAY[session.day_of_week]};UNTIL={until:%Y%m%dT%H%M%SZ}",
                f"SUMMARY:{_escape(f'{section.course.code} {session.session_type} (Sec {section.section_code})')}",
                f"LOCATION:{_escape(session.room or '')}",
                f"DESCRIPTION:{_escape(section.course.title)}",
                "END:VEVENT",
            ]
        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"

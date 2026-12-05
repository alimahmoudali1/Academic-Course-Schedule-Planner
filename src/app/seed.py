"""Load the sample data from src/app/seed_data/*.csv.

- courses.csv              real Zewail City CSAI courses (2026-2027 course catalog)
- sections_fall_2026.csv   made-up sections and meeting times for testing

Run with:  flask --app run seed     (or)     python -m src.app.seed
WARNING: this drops and recreates all tables.
"""
import csv
import os
from datetime import time

from src.app.extensions import db
from src.app.models import Course, ScheduleSession, Section, Semester

DATA_DIR = os.path.join(os.path.dirname(__file__), "seed_data")


def _read_csv(filename):
    with open(os.path.join(DATA_DIR, filename), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _to_time(value):
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def _load_courses():
    rows = _read_csv("courses.csv")
    by_code = {}
    for row in rows:
        course = Course(
            code=row["code"].strip(),
            title=row["title"].strip(),
            credits=int(row["credits"]),
            department=row["department"].strip(),
            description=row["description"].strip(),
        )
        by_code[course.code] = course
        db.session.add(course)

    # Second pass: every course exists, so prerequisites can be linked.
    for row in rows:
        codes = [c.strip() for c in row["prerequisites"].split(";") if c.strip()]
        missing = [c for c in codes if c not in by_code]
        if missing:
            raise ValueError(f"{row['code']}: unknown prerequisite(s) {missing}")
        by_code[row["code"].strip()].prerequisites = [by_code[c] for c in codes]
    return by_code


def _load_sections(by_code, semester, filename):
    sections = {}
    for row in _read_csv(filename):
        key = (row["course_code"], row["section"])
        if key not in sections:
            sections[key] = Section(
                course=by_code[row["course_code"]],
                semester=semester,
                number=row["section"],
                instructor=row["instructor"],
                capacity=int(row["capacity"]),
            )
            db.session.add(sections[key])
        sections[key].sessions.append(
            ScheduleSession(
                session_type=row["session_type"],
                day=row["day"],
                start_time=_to_time(row["start"]),
                end_time=_to_time(row["end"]),
                room=row["room"],
            )
        )


def seed_database():
    db.drop_all()
    db.create_all()

    fall = Semester(name="Fall 2026", is_current=True)
    spring = Semester(name="Spring 2027", is_current=False)
    db.session.add_all([fall, spring])

    by_code = _load_courses()
    _load_sections(by_code, fall, "sections_fall_2026.csv")

    db.session.commit()


if __name__ == "__main__":
    from src.app import create_app

    with create_app().app_context():
        seed_database()
        print("Database seeded.")

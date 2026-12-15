"""Load the sample data from src/app/seed_data/*.csv.

- courses.csv              real Zewail City CSAI courses (2026-2027 course catalog)
- sections_fall_2026.csv   made-up sections and meeting times for testing
- users.csv                demo accounts for local testing only (passwords are hashed with bcrypt)

Run with:  flask --app run seed     (or)     python -m src.app.seed
WARNING: this drops and recreates all tables.
"""
import csv
import os
from datetime import date, time

from src.app.extensions import db
from src.app.models import (
    ADMIN, AcademicTerm, Administrator, Course, CourseSection, ScheduleSession, Student,
)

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


def _load_sections(by_code, term, filename):
    sections = {}
    for row in _read_csv(filename):
        key = (row["course_code"], row["section_code"])
        if key not in sections:
            sections[key] = CourseSection(
                course=by_code[row["course_code"]],
                term=term,
                section_code=row["section_code"],
                instructor=row["instructor"],
                capacity=int(row["capacity"]),
            )
            db.session.add(sections[key])
        sections[key].sessions.append(
            ScheduleSession(
                session_type=row["session_type"],
                day_of_week=row["day_of_week"],
                start_time=_to_time(row["start"]),
                end_time=_to_time(row["end"]),
                room=row["room"],
            )
        )


def _load_users():
    for row in _read_csv("users.csv"):
        cls = Administrator if row["role"] == ADMIN else Student
        user = cls(
            university_id=row["university_id"],
            full_name=row["full_name"],
            email=row["email"].lower(),
            major=row["major"] or None,
        )
        user.set_password(row["password"])
        db.session.add(user)


def seed_database():
    db.drop_all()
    db.create_all()

    # Approximate term dates; the official academic calendar may differ by a few days.
    fall = AcademicTerm(
        name="Fall 2026", start_date=date(2026, 9, 19), end_date=date(2027, 1, 14), is_active=True
    )
    spring = AcademicTerm(
        name="Spring 2027", start_date=date(2027, 2, 6), end_date=date(2027, 6, 3), is_active=False
    )
    db.session.add_all([fall, spring])

    by_code = _load_courses()
    _load_sections(by_code, fall, "sections_fall_2026.csv")
    _load_users()

    from src.app.repositories.grade_repository import GradeRepository
    GradeRepository.seed()

    db.session.commit()


if __name__ == "__main__":
    from src.app import create_app

    with create_app().app_context():
        seed_database()
        print("Database seeded.")

"""Home page controller."""
from flask import Blueprint, render_template
from sqlalchemy.exc import SQLAlchemyError

from src.app.models import Course, Semester

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    try:
        course_count = Course.query.count()
        semester = Semester.current()
    except SQLAlchemyError:
        course_count, semester = None, None
    return render_template("index.html", course_count=course_count, semester=semester)

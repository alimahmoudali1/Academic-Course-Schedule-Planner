"""Home page and health check controller.

GET /        -> home page
GET /health  -> {"status": "ok"} 200, or 503 if the database is down (NFR-04)
"""
from flask import Blueprint, jsonify, render_template
from sqlalchemy.exc import SQLAlchemyError

from src.app.models import AcademicTerm, Course
from src.app.repositories.health_repository import HealthRepository

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    try:
        course_count = Course.count()
        term = AcademicTerm.get_active()
    except SQLAlchemyError:
        course_count, term = None, None
    return render_template("index.html", course_count=course_count, term=term)


@main_bp.route("/health")
def health():
    """NFR-04: used by Docker and the uptime monitor; no login needed."""
    if HealthRepository.database_is_up():
        return jsonify(status="ok"), 200
    return jsonify(status="unavailable"), 503

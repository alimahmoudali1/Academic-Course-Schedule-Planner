"""Home page and health check controller.

GET /          -> home page
GET /dashboard -> student dashboard (FR-24, UC-25), students only
GET /health  -> {"status": "ok"} 200, or 503 if the database is down (NFR-04)
"""
from flask import Blueprint, jsonify, render_template
from sqlalchemy.exc import SQLAlchemyError

from src.app.controllers.auth.auth_controller import current_user, require_role
from src.app.models import STUDENT, AcademicTerm, Course
from src.app.models.student_dashboard import StudentDashboard
from src.app.repositories import BaseRepository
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


@main_bp.route("/dashboard")
@require_role(STUDENT)
def dashboard():
    """FR-24: GPA, completed credits and the active-term plan at a glance. Read-only."""
    try:
        summary = StudentDashboard.build(current_user())
    except SQLAlchemyError:
        BaseRepository.rollback()  # leave the session usable for the error page
        # Same pattern as the planning history page: message + Retry, status 503.
        return render_template("main/dashboard.html", summary=None, load_failed=True), 503
    return render_template("main/dashboard.html", summary=summary, load_failed=False)


@main_bp.route("/health")
def health():
    """NFR-04: used by Docker and the uptime monitor; no login needed."""
    if HealthRepository.database_is_up():
        return jsonify(status="ok"), 200
    return jsonify(status="unavailable"), 503

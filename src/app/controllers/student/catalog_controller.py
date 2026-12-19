"""Catalog controller.

FR-01  Browse Available Courses   -> GET /courses
FR-02  Search and Filter Courses  -> GET /courses?q=...&department=...&credits=...
FR-03  View Course Details        -> GET /courses/<id>
FR-14  View Prerequisite Progress -> same page, prerequisite panel (students only)
"""
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from src.app.controllers.auth.auth_controller import current_user, login_required
from src.app.extensions import db
from src.app.models import AcademicTerm, Course
from src.app.models.prerequisite_checker import PrerequisiteChecker
from src.app.repositories import RecordRepository

catalog_bp = Blueprint("catalog", __name__, url_prefix="/courses")


@catalog_bp.route("/")
@login_required
def list_courses():
    """FR-01 + FR-02: show the catalog, optionally searched and filtered."""
    keyword = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip() or None
    credits_raw = request.args.get("credits", "").strip()
    page = request.args.get("page", 1, type=int)

    # FR-02 alternative flow: an invalid filter value asks the user to correct it.
    credits = None
    if credits_raw:
        if credits_raw.isdigit():
            credits = int(credits_raw)
        else:
            flash("Credit hours must be a whole number. The filter was ignored.", "warning")

    try:
        term = AcademicTerm.get_active()
        departments = Course.departments()
        credit_values = Course.credit_values()

        # FR-02 alternative flow: an unknown department or credit value is ignored,
        # so the list stays unfiltered on that field.
        if department is not None and department not in departments:
            flash(f"Unknown department \"{department}\". The filter was ignored.", "warning")
            department = None
        if credits is not None and credits not in credit_values:
            flash(f"No courses have {credits} credit hours. The filter was ignored.", "warning")
            credits = None

        filtering = bool(keyword or department or credits is not None)
        pagination = Course.search_page(
            keyword=keyword, department=department, credits=credits,
            page=page, per_page=current_app.config["COURSES_PER_PAGE"],
        )
    except SQLAlchemyError:
        # FR-01 alternative flow: database unavailable -> error message + retry.
        db.session.rollback()
        current_app.logger.exception("Catalog query failed")
        return render_template("catalog/unavailable.html"), 503

    return render_template(
        "catalog/list.html",
        courses=pagination.items,
        pagination=pagination,
        term=term,
        departments=departments,
        credit_values=credit_values,
        keyword=keyword,
        department=department,
        credits=credits,
        filtering=filtering,
    )


@catalog_bp.route("/<int:course_id>")
@login_required
def view_course(course_id):
    """FR-03: show one course with its prerequisites and sections."""
    try:
        course = Course.find(course_id)
        term = AcademicTerm.get_active()
        user = current_user()
        # FR-14: Met/Missing for the logged-in student; admins keep the plain list.
        progress = None
        if course is not None and not user.is_admin():
            records = RecordRepository.list_for_student(user.id)
            progress = PrerequisiteChecker.progress(course, records)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Course details query failed")
        return render_template("catalog/unavailable.html"), 503

    if course is None:
        # FR-03 alternative flow: missing course -> error and back to the catalog.
        flash("Course not found.", "error")
        return redirect(url_for("catalog.list_courses"))

    return render_template(
        "catalog/detail.html",
        course=course,
        term=term,
        sections=course.sections_in(term),
        progress=progress,
    )

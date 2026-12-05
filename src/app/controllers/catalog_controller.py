"""Catalog controller.

FR-01  Browse Available Courses   -> GET /courses
FR-02  Search and Filter Courses  -> GET /courses?q=...&department=...&credits=...
FR-03  View Course Details        -> GET /courses/<id>
"""
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models import Course, Semester

catalog_bp = Blueprint("catalog", __name__, url_prefix="/courses")


@catalog_bp.route("/")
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

    filtering = bool(keyword or department or credits is not None)

    try:
        semester = Semester.current()
        query = Course.search(keyword=keyword, department=department, credits=credits)
        pagination = query.paginate(
            page=page,
            per_page=current_app.config["COURSES_PER_PAGE"],
            error_out=False,
        )
        departments = Course.departments()
        credit_values = Course.credit_values()
    except SQLAlchemyError:
        # FR-01 alternative flow: database unavailable -> error message + retry.
        db.session.rollback()
        current_app.logger.exception("Catalog query failed")
        return render_template("catalog/unavailable.html"), 503

    return render_template(
        "catalog/list.html",
        courses=pagination.items,
        pagination=pagination,
        semester=semester,
        departments=departments,
        credit_values=credit_values,
        keyword=keyword,
        department=department,
        credits=credits,
        filtering=filtering,
    )


@catalog_bp.route("/<int:course_id>")
def course_details(course_id):
    """FR-03: show one course with its prerequisites and sections."""
    try:
        course = db.session.get(Course, course_id)
        semester = Semester.current()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Course details query failed")
        return render_template("catalog/unavailable.html"), 503

    if course is None:
        # FR-03 alternative flow: missing course -> error and back to the catalog.
        flash("That course was not found in the catalog.", "error")
        return redirect(url_for("catalog.list_courses"))

    return render_template(
        "catalog/detail.html",
        course=course,
        semester=semester,
        sections=course.sections_in(semester),
    )

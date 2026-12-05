
"""Semester plan controller: FR-04, FR-05 and FR-11."""

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from src.app.controllers.auth_controller import current_user, require_role
from src.app.models import AcademicTerm, SemesterPlan, STUDENT
from src.app.models.completed_course_record import CompletedCourseRecord

plans_bp = Blueprint("plans", __name__, url_prefix="/plans")


@plans_bp.route("/new", methods=["GET"])
@require_role(STUDENT)
def new_plan():
    terms = SemesterPlan.terms_for_new_plan()
    return render_template("plans/new.html", terms=terms)


@plans_bp.route("/", methods=["POST"])
@require_role(STUDENT)
def create_plan():
    term_id = request.form.get("term_id", type=int)

    if term_id is None:
        flash("Please select an academic term.", "error")
        return redirect(url_for("plans.new_plan"))

    result, plan = SemesterPlan.create(
        current_user().id,
        term_id,
    )

    if not result.ok:
        for error in result.errors:
            flash(error, "error")
        return redirect(url_for("plans.new_plan"))

    flash("Semester plan created successfully.", "success")
    return redirect(url_for("plans.detail", plan_id=plan.id))


@plans_bp.route("/<int:plan_id>", methods=["GET"])
@require_role(STUDENT)
def detail(plan_id):
    plan = SemesterPlan.find_for_student(
        plan_id,
        current_user().id,
    )

    if plan is None:
        abort(403)

    records = CompletedCourseRecord.query.filter_by(
        student_id=current_user().id
    ).all()

    return render_template(
        "plans/detail.html",
        plan=plan,
        sections=plan.sections,
        available_sections=plan.available_sections(),
        records=records,
        conflicts=plan.find_all_conflicts(),
    )


@plans_bp.route("/<int:plan_id>/sections", methods=["POST"])
@require_role(STUDENT)
def add_section(plan_id):
    plan = SemesterPlan.find_for_student(
        plan_id,
        current_user().id,
    )

    if plan is None:
        abort(403)

    section_id = request.form.get("section_id", type=int)

    if section_id is None:
        flash("Please select a course section.", "error")
        return redirect(url_for("plans.detail", plan_id=plan.id))

    records = CompletedCourseRecord.query.filter_by(
        student_id=current_user().id
    ).all()

    result = plan.add_section_by_id(section_id, records)

    for error in result.errors:
        flash(error, "error")

    if result.ok:
        flash("Course section added successfully.", "success")

    return redirect(url_for("plans.detail", plan_id=plan.id))


@plans_bp.route(
    "/<int:plan_id>/sections/<int:section_id>/delete",
    methods=["POST"],
)
@require_role(STUDENT)
def remove_section(plan_id, section_id):
    plan = SemesterPlan.find_for_student(
        plan_id,
        current_user().id,
    )

    if plan is None:
        abort(403)

    result = plan.remove_section(section_id)

    for error in result.errors:
        flash(error, "error")

    if result.ok:
        flash("Course section removed successfully.", "success")

    return redirect(url_for("plans.detail", plan_id=plan.id))

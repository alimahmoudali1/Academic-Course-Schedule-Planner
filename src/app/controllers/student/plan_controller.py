"""Plan controller (FR-04 Create a semester plan, FR-05 Add a section, FR-08 Weekly timetable,
FR-11 Remove a section, FR-12 Change a section, FR-20 Plan summary; bonus FR-22 Export, FR-25 Copy).

GET  /plans/new                                   -> new_plan()          my plans + create form
POST /plans                                       -> create_plan()       FR-04
GET  /plans/<plan_id>                             -> view_plan()         the plan page
POST /plans/<plan_id>/sections                    -> add_section()       FR-05 (SD-2)
POST /plans/<plan_id>/sections/<section_id>/delete-> remove_section()    FR-11
GET  /plans/<plan_id>/courses/<course_id>/alternatives -> list_alternatives()  FR-12 (SD-3)
POST /plans/<plan_id>/sections/<section_id>/replace    -> change_section()     FR-12 (SD-3)
GET  /plans/<plan_id>/export.csv, /export.ics           -> export_csv(), export_ics()  FR-22
GET, POST /plans/<plan_id>/copy                          -> copy_plan()          FR-25
POST /plans/add                                   -> add_from_catalog()  "Add to plan" on a course page
GET  /plans/<plan_id>/timetable                   -> view_timetable()    FR-08 weekly grid
GET  /plans/<plan_id>/summary                     -> view_summary()      FR-20 read-only summary
GET  /plans                                       -> view_history()      FR-15 planning history

Only students have plans, so every route uses require_role(STUDENT), which
also requires login. A student can only open their own plans: any other plan
id gets 403. Every rule is in SemesterPlan; this controller reads the form,
calls the model and shows the result.
"""
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for

from src.app.controllers.auth.auth_controller import current_user, require_role
from src.app.models import STUDENT, SemesterPlan
from src.app.models.plan_export import NOTHING_TO_EXPORT, PlanExporter
from src.app.models.plan_summary import build_summary
from src.app.models.timetable import build_timetable
from src.app.repositories import RecordRepository

plans_bp = Blueprint("plans", __name__, url_prefix="/plans")


def _own_plan_or_403(plan_id):
    plan = SemesterPlan.find_for_student(plan_id, current_user().id)
    if plan is None:
        abort(403)  # someone else's plan, or no such plan: never reveal which
    return plan


def _render_new(errors=None, term_id=None, status=200):
    student = current_user()
    return (
        render_template(
            "plans/new.html",
            plans=SemesterPlan.list_for_student(student.id),
            terms=SemesterPlan.terms_for_form(),
            selected_term_id=term_id,
            errors=errors or [],
        ),
        status,
    )


def _add_and_report(plan, section):
    """FR-05: run every check through the model and flash the outcome."""
    records = RecordRepository.list_for_student(current_user().id)
    result = plan.add_section(section, records)
    if result.ok:
        flash(f"{section.course.code}-{section.section_code} added to your plan.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return result


@plans_bp.route("/new", methods=["GET"])
@require_role(STUDENT)
def new_plan():
    return _render_new()


@plans_bp.route("", methods=["POST"])
@require_role(STUDENT)
def create_plan():
    term_id = request.form.get("term_id", type=int)
    student_id = current_user().id
    already = term_id is not None and SemesterPlan.find_for(student_id, term_id) is not None

    result, plan = SemesterPlan.create(student_id, term_id)
    if not result.ok:
        return _render_new(errors=result.errors, term_id=term_id, status=400)

    if already:
        flash(f"You already have a plan for {plan.term.name}, so it was opened.", "info")
    else:
        flash(f"Plan for {plan.term.name} created.", "success")
    return redirect(url_for("plans.view_plan", plan_id=plan.id))


@plans_bp.route("/<int:plan_id>", methods=["GET"])
@require_role(STUDENT)
def view_plan(plan_id):
    plan = _own_plan_or_403(plan_id)
    editable = plan.is_editable()
    return render_template(
        "plans/detail.html",
        plan=plan,
        editable=editable,
        sections=plan.ordered_sections(),
        conflicts=plan.find_all_conflicts(),
        available=plan.available_sections() if editable else [],
    )


@plans_bp.route("/<int:plan_id>/sections", methods=["POST"])
@require_role(STUDENT)
def add_section(plan_id):
    plan = _own_plan_or_403(plan_id)
    section = SemesterPlan.find_section(request.form.get("section_id", type=int))
    if section is None:
        flash("Please choose a section.", "error")
    else:
        _add_and_report(plan, section)
    return redirect(url_for("plans.view_plan", plan_id=plan.id))


@plans_bp.route("/<int:plan_id>/sections/<int:section_id>/delete", methods=["POST"])
@require_role(STUDENT)
def remove_section(plan_id, section_id):
    plan = _own_plan_or_403(plan_id)
    result = plan.remove_section(section_id)
    if result.ok:
        flash("Section removed from your plan.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("plans.view_plan", plan_id=plan.id))


@plans_bp.route("/<int:plan_id>/courses/<int:course_id>/alternatives", methods=["GET"])
@require_role(STUDENT)
def list_alternatives(plan_id, course_id):
    """FR-12 (SD-3, part 1): the other sections of a planned course, each marked Fits or Conflicts."""
    plan = _own_plan_or_403(plan_id)
    current = plan.planned_section_for(course_id)
    if current is None:
        flash("That course is not in your plan.", "error")
        return redirect(url_for("plans.view_plan", plan_id=plan.id))
    return render_template(
        "plans/alternatives.html",
        plan=plan,
        current=current,
        options=plan.alternatives_for(course_id),
        editable=plan.is_editable(),
    )


@plans_bp.route("/<int:plan_id>/sections/<int:section_id>/replace", methods=["POST"])
@require_role(STUDENT)
def change_section(plan_id, section_id):
    """FR-12 (SD-3, part 2): replace the planned section; the rules are in SemesterPlan.change_section."""
    plan = _own_plan_or_403(plan_id)
    old = next((s for s in plan.sections if s.id == section_id), None)
    new_section = SemesterPlan.find_section(request.form.get("new_section_id", type=int))
    result = plan.change_section(section_id, new_section)
    if result.ok:
        flash(f"{new_section.course.code}: section {old.section_code} changed to {new_section.section_code}.",
              "success")
        return redirect(url_for("plans.view_plan", plan_id=plan.id))
    for error in result.errors:
        flash(error, "error")
    if old is None:
        return redirect(url_for("plans.view_plan", plan_id=plan.id))
    return redirect(url_for("plans.list_alternatives", plan_id=plan.id, course_id=old.course_id))


def _download(plan, text, extension, mimetype):
    """FR-22: send the exported text as a file; an empty plan gives no file."""
    if plan.is_empty():
        flash(NOTHING_TO_EXPORT, "error")
        return redirect(url_for("plans.view_summary", plan_id=plan.id))
    name = PlanExporter.file_name(plan, extension)
    return Response(text, mimetype=mimetype, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@plans_bp.route("/<int:plan_id>/export.csv", methods=["GET"])
@require_role(STUDENT)
def export_csv(plan_id):
    """FR-22: one CSV row per planned session. Exporting never changes data."""
    plan = _own_plan_or_403(plan_id)
    return _download(plan, PlanExporter.to_csv(plan), "csv", "text/csv")


@plans_bp.route("/<int:plan_id>/export.ics", methods=["GET"])
@require_role(STUDENT)
def export_ics(plan_id):
    """FR-22: one weekly calendar event per session, between the term's dates."""
    plan = _own_plan_or_403(plan_id)
    return _download(plan, PlanExporter.to_ics(plan), "ics", "text/calendar")


@plans_bp.route("/<int:plan_id>/copy", methods=["GET", "POST"])
@require_role(STUDENT)
def copy_plan(plan_id):
    """FR-25: copy a plan into a new plan for another term; the rules are in SemesterPlan.copy_to."""
    plan = _own_plan_or_403(plan_id)
    terms = [t for t in SemesterPlan.terms_for_form() if t.id != plan.term_id]
    if request.method == "GET":
        return render_template("plans/copy.html", plan=plan, terms=terms, result=None)

    term_id = request.form.get("term_id", type=int)
    existing = SemesterPlan.find_for(plan.student_id, term_id) if term_id else None
    result = plan.copy_to(term_id)
    if not result.ok:
        return render_template("plans/copy.html", plan=plan, terms=terms, result=result,
                               existing=existing, selected_term_id=term_id), 400

    copied = len(result.copied)
    flash(f"Copied {copied} section{'' if copied == 1 else 's'} to {result.plan.term.name}.", "success")
    for label, reason in result.skipped:
        flash(f"Not copied: {label}. {reason}", "warning")
    return redirect(url_for("plans.view_plan", plan_id=result.plan.id))


@plans_bp.route("/add", methods=["POST"])
@require_role(STUDENT)
def add_from_catalog():
    """FR-05 from the course details page: add to the student's plan for that section's term."""
    section = SemesterPlan.find_section(request.form.get("section_id", type=int))
    if section is None:
        flash("That section does not exist.", "error")
        return redirect(url_for("catalog.list_courses"))

    plan = SemesterPlan.find_for(current_user().id, section.term_id)
    if plan is None:
        flash(f"Create your plan for {section.term.name} first, then add sections.", "info")
        return redirect(url_for("plans.new_plan"))

    _add_and_report(plan, section)
    return redirect(url_for("plans.view_plan", plan_id=plan.id))


@plans_bp.route("/<int:plan_id>/timetable", methods=["GET"])
@require_role(STUDENT)
def view_timetable(plan_id):
    """FR-08: the plan as a weekly grid. Read-only; the grid is built by build_timetable."""
    plan = _own_plan_or_403(plan_id)
    return render_template(
        "plans/timetable.html",
        plan=plan,
        timetable=build_timetable(plan.ordered_sections()),
        total_credits=plan.total_credits(),
    )


@plans_bp.route("/<int:plan_id>/summary", methods=["GET"])
@require_role(STUDENT)
def view_summary(plan_id):
    """FR-20 (SD-4): a read-only summary of the plan. Generating it never changes data."""
    plan = _own_plan_or_403(plan_id)
    return render_template("plans/summary.html", plan=plan, summary=build_summary(plan))


@plans_bp.route("", methods=["GET"])
@require_role(STUDENT)
def view_history():
    """FR-15 (UC-13): every plan, newest term first; past-term plans open read-only (view_plan)."""
    plans = SemesterPlan.history_for(current_user().id)
    if plans is None:
        # FR-15 alternative: a load failure shows an error with Retry.
        return render_template("plans/history.html", plans=[], load_failed=True), 503
    return render_template("plans/history.html", plans=plans, load_failed=False)

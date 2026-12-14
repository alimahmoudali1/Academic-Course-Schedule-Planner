"""Admin section controller (FR-17 Manage sections, FR-18 Section capacities; UC-18, UC-19, SD-6).

GET       /admin/sections                          -> list_sections()    term and course pickers + section list
GET, POST /admin/sections/new                      -> create_section()   section, capacity and session rows
GET, POST /admin/sections/<section_id>/edit        -> update_section()
POST      /admin/sections/<section_id>/delete      -> delete_section()   refused while a plan uses it
POST      /admin/sections/<section_id>/capacity    -> set_capacity()     FR-18

Every route uses require_role(ADMIN), which also requires login: students get
403 (NFR-03). Every rule is in CourseSection and ScheduleSession; this
controller reads the form, calls the model and shows the result.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from src.app.controllers.auth.auth_controller import require_role
from src.app.models import ADMIN, AcademicTerm, Course, CourseSection
from src.app.models.schedule_session import DAY_ORDER, SESSION_TYPES

admin_sections_bp = Blueprint("admin_sections", __name__, url_prefix="/admin/sections")

SESSION_ROWS = 4  # empty session rows shown on the form


def _section_or_404(section_id):
    section = CourseSection.find(section_id)
    if section is None:
        abort(404)
    return section


def _session_rows_from_request():
    """The session rows of the form as a list of dicts (blank rows are skipped by the model)."""
    columns = {key: request.form.getlist(f"session_{key}") for key in ("type", "day", "start", "end", "room")}
    count = max((len(values) for values in columns.values()), default=0)
    return [
        {key: (values[i] if i < len(values) else "") for key, values in columns.items()}
        for i in range(count)
    ]


def _rows_for_form(rows):
    """Existing rows plus empty ones, so the form always shows SESSION_ROWS rows or more."""
    rows = list(rows)
    while len(rows) < SESSION_ROWS:
        rows.append({"type": "Lecture", "day": "", "start": "", "end": "", "room": ""})
    return rows


def _rows_of(section):
    return [
        {"type": s.session_type, "day": s.day_of_week, "start": s.start_time.strftime("%H:%M"),
         "end": s.end_time.strftime("%H:%M"), "room": s.room or ""}
        for s in section.ordered_sessions
    ]


def _render_form(form, rows, section=None, errors=None, status=200):
    return (
        render_template(
            "admin/section_form.html",
            form=form, rows=_rows_for_form(rows), section=section, errors=errors or [],
            courses=Course.all_for_admin(), terms=AcademicTerm.list_all(),
            session_types=SESSION_TYPES, days=DAY_ORDER,
        ),
        status,
    )


@admin_sections_bp.route("", methods=["GET"])
@require_role(ADMIN)
def list_sections():
    raw_term = request.args.get("term_id")
    if raw_term is None:  # first visit: show the active term
        active = AcademicTerm.get_active()
        term_id = active.id if active else None
    else:  # "" means all terms
        term_id = request.args.get("term_id", type=int)
    course_id = request.args.get("course_id", type=int)
    return render_template(
        "admin/sections.html",
        sections=CourseSection.list_for(term_id=term_id, course_id=course_id),
        terms=AcademicTerm.list_all(), courses=Course.all_for_admin(),
        term_id=term_id, course_id=course_id,
    )


@admin_sections_bp.route("/new", methods=["GET", "POST"])
@require_role(ADMIN)
def create_section():
    if request.method == "GET":
        form = {
            "course_id": request.args.get("course_id", type=int),
            "term_id": request.args.get("term_id", type=int),
        }
        return _render_form(form=form, rows=[])

    form = {
        "course_id": request.form.get("course_id", type=int),
        "term_id": request.form.get("term_id", type=int),
        "section_code": request.form.get("section_code", ""),
        "instructor": request.form.get("instructor", ""),
        "capacity": request.form.get("capacity", ""),
    }
    rows = _session_rows_from_request()
    result = CourseSection.create(
        form["course_id"], form["term_id"], form["section_code"],
        form["instructor"], form["capacity"], rows,
    )
    if not result.ok:
        # UC-18 alternative: every reason is shown and nothing is saved.
        return _render_form(form=form, rows=rows, errors=result.errors, status=400)
    flash("Section saved with its sessions.", "success")
    return redirect(url_for("admin_sections.list_sections", term_id=form["term_id"]))


@admin_sections_bp.route("/<int:section_id>/edit", methods=["GET", "POST"])
@require_role(ADMIN)
def update_section(section_id):
    section = _section_or_404(section_id)
    if request.method == "GET":
        form = {
            "course_id": section.course_id, "term_id": section.term_id,
            "section_code": section.section_code, "instructor": section.instructor or "",
            "capacity": section.capacity,
        }
        return _render_form(form=form, rows=_rows_of(section), section=section)

    form = {
        "course_id": section.course_id, "term_id": section.term_id,  # not editable
        "section_code": request.form.get("section_code", ""),
        "instructor": request.form.get("instructor", ""),
        "capacity": request.form.get("capacity", ""),
    }
    rows = _session_rows_from_request()
    result = section.update(form["section_code"], form["instructor"], form["capacity"], rows)
    if not result.ok:
        return _render_form(form=form, rows=rows, section=section, errors=result.errors, status=400)
    flash(f"Section {section.label} updated.", "success")
    return redirect(url_for("admin_sections.list_sections", term_id=section.term_id))


@admin_sections_bp.route("/<int:section_id>/delete", methods=["POST"])
@require_role(ADMIN)
def delete_section(section_id):
    section = _section_or_404(section_id)
    label, term_id = section.label, section.term_id
    result = section.delete()
    if result.ok:
        flash(f"Section {label} deleted.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("admin_sections.list_sections", term_id=term_id))


@admin_sections_bp.route("/<int:section_id>/capacity", methods=["POST"])
@require_role(ADMIN)
def set_capacity(section_id):
    section = _section_or_404(section_id)
    result = section.set_capacity(request.form.get("capacity", ""))
    if result.ok:
        flash(f"Capacity of {section.label} set to {section.capacity}.", "success")
    else:
        # UC-19 alternative: an invalid value is refused and the old value kept.
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("admin_sections.list_sections", term_id=section.term_id))

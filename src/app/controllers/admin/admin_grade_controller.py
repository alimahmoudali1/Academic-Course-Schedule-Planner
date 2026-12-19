"""Admin grading-scale controller (bonus FR-23 Manage the grading scale, UC-24; Ziad Massad).

GET  /admin/grades                    -> list_grades()   the scale, with edit and delete
POST /admin/grades                    -> add_grade()
POST /admin/grades/<grade_id>/edit    -> update_grade()  a used grade or F keeps its label
POST /admin/grades/<grade_id>/delete  -> delete_grade()  refused for F and for used grades

Every route uses require_role(ADMIN) (NFR-03). The rules are in GradeScale; GPA (FR-10) reads the
scale through GradeRepository and the grading Strategy, so a change here needs no code change.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from src.app.controllers.auth.auth_controller import require_role
from src.app.models import ADMIN
from src.app.models.grade_scale import GradeScale
from src.app.repositories import GradeRepository

admin_grades_bp = Blueprint("admin_grades", __name__, url_prefix="/admin/grades")


def _grade_or_404(grade_id):
    grade = GradeRepository.get(grade_id)
    if grade is None:
        abort(404)
    return grade


def _form():
    return (request.form.get("grade_label", ""), request.form.get("grade_points", ""),
            request.form.get("is_pass_fail") == "on")


def _render(form=None, errors=None, status=200):
    return render_template("admin/grades.html", grades=GradeRepository.all(),
                           form=form or {}, errors=errors or []), status


@admin_grades_bp.route("", methods=["GET"])
@require_role(ADMIN)
def list_grades():
    return _render()


@admin_grades_bp.route("", methods=["POST"])
@require_role(ADMIN)
def add_grade():
    label, points, pass_fail = _form()
    result = GradeScale.create(label, points, pass_fail)
    if not result.ok:
        form = {"grade_label": label, "grade_points": points, "is_pass_fail": pass_fail}
        return _render(form=form, errors=result.errors, status=400)
    flash(f"Grade {GradeScale.normalize(label)} added.", "success")
    return redirect(url_for("admin_grades.list_grades"))


@admin_grades_bp.route("/<int:grade_id>/edit", methods=["POST"])
@require_role(ADMIN)
def update_grade(grade_id):
    grade = _grade_or_404(grade_id)
    old = grade.grade_label
    result = grade.update(*_form())
    if result.ok:
        flash(f"Grade {old} updated.", "success")
    else:
        for error in result.errors:
            flash(f"{old}: {error}", "error")
    return redirect(url_for("admin_grades.list_grades"))


@admin_grades_bp.route("/<int:grade_id>/delete", methods=["POST"])
@require_role(ADMIN)
def delete_grade(grade_id):
    grade = _grade_or_404(grade_id)
    label = grade.grade_label
    result = grade.delete()
    if result.ok:
        flash(f"Grade {label} removed.", "success")
    else:
        for error in result.errors:
            flash(f"{label}: {error}", "error")
    return redirect(url_for("admin_grades.list_grades"))

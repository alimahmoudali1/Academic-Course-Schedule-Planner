"""Record controller (FR-13 Manage Completed Course Records, UC-11).

GET  /records                     -> list_records()       table + add form
POST /records                     -> add_record()         course code, term, optional grade
POST /records/<record_id>/edit    -> edit_record()        change term or grade
POST /records/<record_id>/delete  -> delete_record()      after the page's confirmation

Only students have completed courses (UC-11 actor), so every route uses
require_role(STUDENT), which also requires login. A student can only open
their own records: any other record id gets 403. Every rule is in
CompletedCourseRecord; this controller reads the form, calls the model for
changes and the repositories for reads, and shows the result.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from src.app.controllers.auth.auth_controller import current_user, require_role
from src.app.models import STUDENT, CompletedCourseRecord
from src.app.repositories import GradeRepository, RecordRepository

records_bp = Blueprint("records", __name__, url_prefix="/records")


def _render_list(form=None, errors=None, status=200):
    """The records page; `form` and `errors` refill the add form after a refusal."""
    student = current_user()
    return (
        render_template(
            "records/list.html",
            records=RecordRepository.list_for_student(student.id),
            terms=RecordRepository.terms_for_form(),
            grades=GradeRepository.all(),
            form=form or {},
            errors=errors or [],
        ),
        status,
    )


def _own_record_or_403(record_id):
    record = RecordRepository.find_for_student(record_id, current_user().id)
    if record is None:
        abort(403)  # someone else's record, or no such record: never reveal which
    return record


@records_bp.route("", methods=["GET"])
@require_role(STUDENT)
def list_records():
    return _render_list()


@records_bp.route("", methods=["POST"])
@require_role(STUDENT)
def add_record():
    form = {
        "course_code": request.form.get("course_code", ""),
        "term_id": request.form.get("term_id", type=int),
        "grade": request.form.get("grade", ""),
    }
    result = CompletedCourseRecord.create(
        current_user().id, form["course_code"], form["term_id"], form["grade"]
    )
    if not result.ok:
        # Show every reason and keep what the student typed (UC-11 alternatives).
        return _render_list(form=form, errors=result.errors, status=400)
    flash("Completed course added.", "success")
    return redirect(url_for("records.list_records"))


@records_bp.route("/<int:record_id>/edit", methods=["POST"])
@require_role(STUDENT)
def edit_record(record_id):
    record = _own_record_or_403(record_id)
    result = record.update(
        request.form.get("term_id", type=int), request.form.get("grade", "")
    )
    if result.ok:
        flash("Record updated.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("records.list_records"))


@records_bp.route("/<int:record_id>/delete", methods=["POST"])
@require_role(STUDENT)
def delete_record(record_id):
    record = _own_record_or_403(record_id)
    result = record.delete()
    if result.ok:
        flash("Record deleted.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("records.list_records"))

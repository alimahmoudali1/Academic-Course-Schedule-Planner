"""Admin course controller (FR-16 Manage course catalog, UC-17; FR-19 prerequisites, UC-20).

GET       /admin                                -> dashboard()           admin home: opens Manage Courses
GET       /admin/courses                        -> list_courses_admin()  every course, with edit and delete
GET, POST /admin/courses/new                    -> create_course()
GET, POST /admin/courses/<course_id>/edit       -> update_course()       the code can't change
POST      /admin/courses/<course_id>/delete     -> delete_course()       refused while the course is in use
POST      /admin/courses/<course_id>/prerequisites              -> add_prerequisite()     FR-19 (SD-5)
POST      /admin/courses/<course_id>/prerequisites/<id>/delete  -> remove_prerequisite()  FR-19

Every route uses require_role(ADMIN), which also requires login: students get
403 (NFR-03). Every rule is in the Course model; this controller reads the form,
calls the model and shows the result.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from src.app.controllers.auth.auth_controller import require_role
from src.app.models import ADMIN, Course

# "admin.dashboard" is the endpoint the navbar and the login redirect look for
# (UC-21 step 4: an administrator lands on Manage Courses).
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
admin_courses_bp = Blueprint("admin_courses", __name__, url_prefix="/admin/courses")


@admin_bp.route("", methods=["GET"])
@require_role(ADMIN)
def dashboard():
    return redirect(url_for("admin_courses.list_courses_admin"))


def _course_or_404(course_id):
    course = Course.find(course_id)
    if course is None:
        abort(404)
    return course


def _form_values():
    return {
        "code": request.form.get("code", ""),
        "title": request.form.get("title", ""),
        "department": request.form.get("department", ""),
        "credits": request.form.get("credits", ""),
        "description": request.form.get("description", ""),
    }


def _render_form(form, course=None, errors=None, status=200):
    choices = course.prerequisite_choices() if course is not None else []  # FR-19 panel (edit page only)
    return (
        render_template("admin/course_form.html", form=form, course=course, errors=errors or [],
                        prerequisite_choices=choices),
        status,
    )


@admin_courses_bp.route("", methods=["GET"])
@require_role(ADMIN)
def list_courses_admin():
    return render_template("admin/courses.html", courses=Course.all_for_admin())


@admin_courses_bp.route("/new", methods=["GET", "POST"])
@require_role(ADMIN)
def create_course():
    if request.method == "GET":
        return _render_form(form={})

    form = _form_values()
    result = Course.create(
        form["code"], form["title"], form["department"], form["credits"], form["description"]
    )
    if not result.ok:
        # UC-17 alternative: invalid or duplicate data is refused with every reason.
        return _render_form(form=form, errors=result.errors, status=400)
    flash(f"Course {Course.normalize_code(form['code'])} added.", "success")
    return redirect(url_for("admin_courses.list_courses_admin"))


@admin_courses_bp.route("/<int:course_id>/edit", methods=["GET", "POST"])
@require_role(ADMIN)
def update_course(course_id):
    course = _course_or_404(course_id)
    if request.method == "GET":
        form = {
            "code": course.code, "title": course.title, "department": course.department,
            "credits": course.credits, "description": course.description or "",
        }
        return _render_form(form=form, course=course)

    form = _form_values()
    form["code"] = course.code  # FR-16: the code can't be changed after creation
    result = course.update(form["title"], form["department"], form["credits"], form["description"])
    if not result.ok:
        return _render_form(form=form, course=course, errors=result.errors, status=400)
    flash(f"Course {course.code} updated.", "success")
    return redirect(url_for("admin_courses.list_courses_admin"))


@admin_courses_bp.route("/<int:course_id>/delete", methods=["POST"])
@require_role(ADMIN)
def delete_course(course_id):
    course = _course_or_404(course_id)
    code = course.code
    result = course.delete()
    if result.ok:
        flash(f"Course {code} deleted.", "success")
    else:
        # UC-17 alternative: a blocked delete names what still uses the course.
        for error in result.errors:
            flash(error, "error")
    return redirect(url_for("admin_courses.list_courses_admin"))


# ----- FR-19 Manage course prerequisites (Ziad Massad) ----------------------------------

def _back_to_prerequisites(course):
    return redirect(url_for("admin_courses.update_course", course_id=course.id) + "#prerequisites")


@admin_courses_bp.route("/<int:course_id>/prerequisites", methods=["POST"])
@require_role(ADMIN)
def add_prerequisite(course_id):
    """FR-19 (SD-5): the rules, including cycle detection, are in Course.add_prerequisite."""
    course = _course_or_404(course_id)
    prerequisite = Course.find(request.form.get("prerequisite_id", type=int) or 0)
    result = course.add_prerequisite(prerequisite)
    if result.ok:
        flash(f"{prerequisite.code} is now a prerequisite of {course.code}.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return _back_to_prerequisites(course)


@admin_courses_bp.route("/<int:course_id>/prerequisites/<int:prerequisite_id>/delete", methods=["POST"])
@require_role(ADMIN)
def remove_prerequisite(course_id, prerequisite_id):
    course = _course_or_404(course_id)
    prerequisite = Course.find(prerequisite_id)
    result = course.remove_prerequisite(prerequisite)
    if result.ok:
        flash(f"{prerequisite.code} is no longer a prerequisite of {course.code}.", "success")
    else:
        for error in result.errors:
            flash(error, "error")
    return _back_to_prerequisites(course)

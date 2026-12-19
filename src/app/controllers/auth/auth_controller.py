"""Auth controller (UC-21 Log In, NFR-03, SD-1).

GET, POST /login   -> log in with email and password
POST      /logout  -> end the session
GET, POST /account/password -> change your own password (FR-21, any logged-in user)

Other controllers protect their routes with:
    @login_required             any logged-in user
    @require_role(ADMIN)        administrators only (students get 403)
"""
from functools import wraps
from urllib.parse import urlsplit

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for,
)
from sqlalchemy.exc import SQLAlchemyError

from src.app.extensions import db
from src.app.models.user import PASSWORD_CHANGED
from src.app.repositories import UserRepository

auth_bp = Blueprint("auth", __name__)

GENERIC_LOGIN_ERROR = "Incorrect email or password."


# ----- Current user -----------------------------------------------------------

@auth_bp.before_app_request
def load_current_user():
    """Put the logged-in user (or None) on g.user for every request."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is None:
        return
    try:
        g.user = UserRepository.find(user_id)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not load the logged-in user")
        return
    if g.user is None:  # the account was deleted: drop the stale session
        session.clear()


def current_user():
    """The logged-in User, or None."""
    return g.get("user")


# ----- Decorators -------------------------------------------------------------

def login_required(view):
    """Send anonymous users to the login page, then back to where they were going."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def require_role(role):
    """Allow only users with this role; others get 403 (SD-1 alternative flow)."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user().role != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


# ----- Routes -----------------------------------------------------------------

def _safe_next(target):
    """Only follow redirects to a path on this site (no open redirects)."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    parts = urlsplit(target)
    if parts.scheme or parts.netloc:
        return None
    return target


def _home_for(user):
    """UC-21 step 4: students go to their Dashboard (FR-24), administrators to Manage Courses."""
    if user.is_admin() and "admin.dashboard" in current_app.view_functions:
        return url_for("admin.dashboard")
    if not user.is_admin() and "main.dashboard" in current_app.view_functions:
        return url_for("main.dashboard")
    return url_for("catalog.list_courses")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user() is not None:
        return redirect(_home_for(current_user()))

    next_url = _safe_next(request.values.get("next"))
    email = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        try:
            user = UserRepository.find_by_email(email)
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Login query failed")
            flash("We couldn't reach the database. Please try again.", "error")
            return render_template("auth/login.html", email=email, next_url=next_url), 503

        if user is None or not user.check_password(password):
            # One generic message, so the page never reveals which emails exist.
            flash(GENERIC_LOGIN_ERROR, "error")
            return render_template("auth/login.html", email=email, next_url=next_url), 401

        session.clear()  # new session on login (prevents session fixation)
        session["user_id"] = user.id
        session["role"] = user.role
        flash(f"Welcome, {user.full_name}.", "success")
        return redirect(next_url or _home_for(user))

    return render_template("auth/login.html", email=email, next_url=next_url)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    """FR-21: the rules are in User.change_password; this only reads the form and reports."""
    if request.method == "POST":
        result = current_user().change_password(
            request.form.get("current_password", ""),
            request.form.get("new_password", ""),
            request.form.get("confirm_password", ""),
        )
        if result.ok:
            flash(PASSWORD_CHANGED, "success")  # the session is kept: the user stays logged in
            return redirect(url_for("auth.change_password"))
        for error in result.errors:
            flash(error, "error")
        return render_template("auth/change_password.html"), 400
    return render_template("auth/change_password.html")

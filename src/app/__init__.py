"""Academic Course & Schedule Planner - Flask application package.

The project follows the Model-View-Controller (MVC) pattern:
    src/app/models/       -> Model layer (SQLAlchemy classes, data rules and queries)
    src/app/views/        -> View layer (Jinja2 templates; CSS in src/app/static)
    src/app/controllers/  -> Controller layer (Flask Blueprints that handle requests)
"""
import os

from flask import Flask, render_template, url_for
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.routing import BuildError

from src.app.config import CONFIGS
from src.app.extensions import csrf, db


def create_app(config_name=None):
    """Build and configure the Flask application."""
    config_name = config_name or os.environ.get("APP_ENV", "development")

    app = Flask(
        __name__,
        template_folder="views/templates",
        static_folder="static",
    )
    app.config.from_object(CONFIGS[config_name])

    db.init_app(app)
    csrf.init_app(app)

    # Import models so SQLAlchemy knows every table before create_all().
    from src.app import models  # noqa: F401

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_template_helpers(app)
    _register_cli(app)

    with app.app_context():
        db.create_all()

    return app


def _register_blueprints(app):
    """Register every Blueprint, grouped by domain sub-package (bonus 1A).

    controllers/                 shared: main (home page)
    controllers/auth/            log in, log out, login_required, require_role
    controllers/student/         catalog, plans, records
    controllers/admin/           admin courses, admin sections
    """
    # Shared
    from src.app.controllers.main_controller import main_bp
    # Authentication domain
    from src.app.controllers.auth.auth_controller import auth_bp
    # Student domain
    from src.app.controllers.student.record_controller import records_bp
    from src.app.controllers.student.plan_controller import plans_bp
    from src.app.controllers.student.catalog_controller import catalog_bp
    # Administrator domain
    from src.app.controllers.admin.admin_course_controller import admin_bp, admin_courses_bp
    from src.app.controllers.admin.admin_section_controller import admin_sections_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(records_bp)
    app.register_blueprint(plans_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(admin_courses_bp)
    app.register_blueprint(admin_sections_bp)


def _register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/500.html"), 500


def _register_template_helpers(app):
    from src.app.models import AcademicTerm

    @app.context_processor
    def inject_helpers():
        # Lets base.html show a nav link only when that member's page exists,
        # so the navbar never breaks while features are still being merged.
        def has_endpoint(name):
            return name in app.view_functions

        # Sidebar links: the URL of an endpoint, or None when it is not merged yet
        # or needs arguments this page does not have (the link is then shown disabled).
        def nav_url(name, **values):
            if not has_endpoint(name):
                return None
            try:
                return url_for(name, **values)
            except BuildError:
                return None

        # Term label in the top bar. Called only by base.html, so pages that do not
        # show it never query the term; a database error just hides the label.
        def active_term():
            try:
                return AcademicTerm.get_active()
            except SQLAlchemyError:
                db.session.rollback()
                return None

        return {"has_endpoint": has_endpoint, "nav_url": nav_url, "active_term": active_term}


def _register_cli(app):
    @app.cli.command("seed")
    def seed_command():
        """Reset the database and load the sample data."""
        from src.app.seed import seed_database

        seed_database()
        print("Database seeded.")

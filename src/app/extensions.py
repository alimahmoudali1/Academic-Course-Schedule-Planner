"""Shared Flask extensions, created once and bound to the app in create_app()."""
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
csrf = CSRFProtect()  # NFR-03: every POST form must carry a CSRF token

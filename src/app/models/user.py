"""User, Student and Administrator models (Design v1.1, Figure 2c; NFR-03, UC-21).

Student and Administrator share one `users` table (single-table inheritance):
the `role` column says which class a row is.
"""
import uuid
from datetime import datetime, timezone

import bcrypt
from flask import current_app, has_app_context

from src.app.extensions import db

STUDENT = "STUDENT"
ADMIN = "ADMIN"
ROLES = (STUDENT, ADMIN)


def _new_id():
    return str(uuid.uuid4())


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (db.CheckConstraint(f"role IN {ROLES}", name="ck_users_role"),)

    id = db.Column(db.String(36), primary_key=True, default=_new_id)
    university_id = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    major = db.Column(db.String(100))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    __mapper_args__ = {"polymorphic_on": role}

    def __repr__(self):
        return f"<{type(self).__name__} {self.email}>"

    # ----- Passwords (NFR-03: only bcrypt hashes are stored) ----------------

    def set_password(self, raw):
        rounds = current_app.config.get("BCRYPT_ROUNDS", 12) if has_app_context() else 12
        self.password_hash = bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt(rounds)).decode("utf-8")

    def check_password(self, raw):
        if not raw or not self.password_hash:
            return False
        try:
            return bcrypt.checkpw(raw.encode("utf-8"), self.password_hash.encode("utf-8"))
        except ValueError:  # e.g. a password longer than bcrypt's 72-byte limit
            return False

    def is_admin(self):
        return self.role == ADMIN

    # ----- Queries ----------------------------------------------------------

    @classmethod
    def find(cls, user_id):
        """The user with this id, or None."""
        return db.session.get(User, user_id)

    @classmethod
    def find_by_email(cls, email):
        """The user with this email (case-insensitive), or None."""
        email = (email or "").strip().lower()
        if not email:
            return None
        return User.query.filter(db.func.lower(User.email) == email).first()


class Student(User):
    __mapper_args__ = {"polymorphic_identity": STUDENT}


class Administrator(User):
    __mapper_args__ = {"polymorphic_identity": ADMIN}

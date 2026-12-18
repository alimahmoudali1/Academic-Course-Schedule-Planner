"""User, Student and Administrator models (Design v1.1, Figure 2c; NFR-03, UC-21).

Student and Administrator share one `users` table (single-table inheritance):
the `role` column says which class a row is.
"""
from datetime import datetime, timezone

from src.app.adapters.password_hasher import get_password_hasher
from src.app.extensions import db

STUDENT = "STUDENT"
ADMIN = "ADMIN"
ROLES = (STUDENT, ADMIN)


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (db.CheckConstraint(f"role IN {ROLES}", name="ck_users_role"),)

    id = db.Column(db.Integer, primary_key=True)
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
    # Hashing goes through the PasswordHasher adapter (bonus 1D); User never calls bcrypt.

    def set_password(self, raw):
        self.password_hash = get_password_hasher().hash(raw)

    def check_password(self, raw):
        return get_password_hasher().verify(raw, self.password_hash)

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

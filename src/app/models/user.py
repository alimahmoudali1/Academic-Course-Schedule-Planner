"""User, Student and Administrator models (Design v1.1, Figure 2c; NFR-03, UC-21).

Student and Administrator share one `users` table (single-table inheritance):
the `role` column says which class a row is.
"""
from datetime import datetime, timezone

from src.app.adapters.password_hasher import PasswordHasher, get_password_hasher
from src.app.extensions import db
from src.app.models.results import ValidationResult

STUDENT = "STUDENT"
ADMIN = "ADMIN"
ROLES = (STUDENT, ADMIN)

# FR-21 Change password messages
CURRENT_PASSWORD_WRONG = "Current password is incorrect."
NEW_PASSWORD_EMPTY = "Please enter a new password."
NEW_PASSWORD_TOO_LONG = f"New password must be {PasswordHasher.MAX_BYTES} bytes or fewer."
NEW_PASSWORDS_DIFFER = "New passwords do not match."
NEW_PASSWORD_SAME = "New password must be different from the current one."
PASSWORD_CHANGED = "Password changed."
SAVE_FAILED = "Save failed. Your password was not changed."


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

    def change_password(self, current, new, confirm):
        """FR-21: replace the password after checking the current one.

        A wrong current password is reported alone; otherwise every other reason
        is listed. The new hash is saved through BaseRepository, so a database
        error leaves the old password in place. Passwords are never logged.
        """
        if not self.check_password(current):
            return ValidationResult(False, [CURRENT_PASSWORD_WRONG])

        new, confirm = new or "", confirm or ""
        errors = []
        if not new:
            errors.append(NEW_PASSWORD_EMPTY)
        elif len(new.encode("utf-8")) > PasswordHasher.MAX_BYTES:
            errors.append(NEW_PASSWORD_TOO_LONG)
        if new != confirm:
            errors.append(NEW_PASSWORDS_DIFFER)
        if new and new == current:
            errors.append(NEW_PASSWORD_SAME)
        if errors:
            return ValidationResult(False, errors)

        from src.app.repositories.user_repository import UserRepository  # Team Rule 5: no circular import

        return UserRepository.save(SAVE_FAILED, lambda: self.set_password(new))

    def is_admin(self):
        return self.role == ADMIN


class Student(User):
    __mapper_args__ = {"polymorphic_identity": STUDENT}


class Administrator(User):
    __mapper_args__ = {"polymorphic_identity": ADMIN}

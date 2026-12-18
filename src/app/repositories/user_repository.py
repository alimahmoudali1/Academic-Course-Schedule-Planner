"""UserRepository: database work for users (UC-21 Log In, NFR-03).

The password rules stay in User (through the PasswordHasher adapter); this class
only runs queries. AuthController calls it to load the logged-in user and to find
a user by email at login.
"""
from src.app.extensions import db
from src.app.models.user import User
from src.app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):

    @staticmethod
    def find(user_id):
        """The user with this id, or None."""
        return db.session.get(User, user_id)

    @staticmethod
    def find_by_email(email):
        """The user with this email (case-insensitive), or None."""
        email = (email or "").strip().lower()
        if not email:
            return None
        return User.query.filter(db.func.lower(User.email) == email).first()

"""Adapter layer (bonus 1D): wrappers around third-party libraries.

Each adapter gives the app one small interface of its own, so models never
call the library directly and the library can be swapped in one place.
    password_hasher.PasswordHasher   bcrypt, used by the User model (NFR-03)
"""
from src.app.adapters.password_hasher import PasswordHasher, get_password_hasher

__all__ = ["PasswordHasher", "get_password_hasher"]

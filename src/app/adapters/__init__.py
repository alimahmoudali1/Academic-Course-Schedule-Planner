"""Adapter layer (bonus 1D): wrappers around third-party libraries.

Each adapter gives the app one small interface of its own, so models never
call the library directly and the library can be swapped in one place.
Planned: a bcrypt password-hashing adapter used by the User model
(Ahmed Osama, AI).
"""

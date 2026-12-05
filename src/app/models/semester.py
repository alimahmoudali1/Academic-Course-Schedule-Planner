"""Semester model (for example "Fall 2026")."""
from src.app.extensions import db


class Semester(db.Model):
    __tablename__ = "semesters"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)
    is_current = db.Column(db.Boolean, default=False, nullable=False)

    sections = db.relationship("Section", back_populates="semester")

    def __repr__(self):
        return f"<Semester {self.name}>"

    @classmethod
    def current(cls):
        """The semester marked as current, or the latest one if none is marked."""
        return (
            cls.query.filter_by(is_current=True).first()
            or cls.query.order_by(cls.id.desc()).first()
        )

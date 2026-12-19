"""Repository layer (bonus 1C): every database query and save lives here.

Models hold the rules, repositories do the database work, controllers call
repositories for reads and models for changes. Every save goes through
BaseRepository, which commits or rolls back.

Models and controllers never use db.session or Model.query directly
(checked by tests/unit/test_repository_layer.py).
"""
from src.app.repositories.base_repository import BaseRepository
from src.app.repositories.course_repository import CourseRepository
from src.app.repositories.grade_repository import GradeRepository
from src.app.repositories.health_repository import HealthRepository
from src.app.repositories.plan_repository import PlanRepository
from src.app.repositories.record_repository import RecordRepository
from src.app.repositories.section_repository import SectionRepository
from src.app.repositories.term_repository import TermRepository
from src.app.repositories.user_repository import UserRepository

__all__ = [
    "BaseRepository", "CourseRepository", "GradeRepository", "HealthRepository", "PlanRepository",
    "RecordRepository", "SectionRepository", "TermRepository", "UserRepository",
]

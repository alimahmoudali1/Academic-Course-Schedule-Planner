"""Repository layer (bonus 1C): every database query and save lives here.

Models hold the rules, repositories do the database work, controllers call
repositories for reads and models for changes. Every save goes through
BaseRepository, which commits or rolls back.

Each owner moves their own queries here in their own pull request.
"""
from src.app.repositories.base_repository import BaseRepository
from src.app.repositories.grade_repository import GradeRepository
from src.app.repositories.record_repository import RecordRepository
from src.app.repositories.user_repository import UserRepository

__all__ = ["BaseRepository", "GradeRepository", "RecordRepository", "UserRepository"]

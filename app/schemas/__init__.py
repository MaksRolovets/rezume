"""
Pydantic schemas for request/response validation.

Schemas define the structure of API requests and responses,
providing automatic validation and serialization.
"""

from app.schemas.user import (
    UserCreate,
    UserLogin,
    UserResponse,
    Token,
    TokenData,
)
from app.schemas.student import (
    StudentCreate,
    StudentUpdate,
    StudentResponse,
)
from app.schemas.lesson import (
    LessonCreate,
    LessonUpdate,
    LessonResponse,
)

__all__ = [
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "Token",
    "TokenData",
    "StudentCreate",
    "StudentUpdate",
    "StudentResponse",
    "LessonCreate",
    "LessonUpdate",
    "LessonResponse",
]

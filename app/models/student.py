"""
Student model for managing tutor's students.

Each student belongs to one tutor and can have multiple lessons.
"""

from datetime import datetime
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Student(Base):
    """
    Student model.
    
    Represents a student managed by a tutor.
    Contains basic information and notes about the student.
    
    Relationships:
        - tutor: Many-to-one with User model
        - lessons: One-to-many with Lesson model
    """
    
    __tablename__ = "students"
    
    # Primary key
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    
    # Foreign key to tutor
    tutor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID of the tutor who manages this student"
    )
    
    # Student information
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Student's full name"
    )
    age: Mapped[int] = mapped_column(
        Integer,
        nullable=True,
        comment="Student's age (optional)"
    )
    notes: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        comment="Additional notes about the student"
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
        comment="Student record creation timestamp"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
        comment="Last update timestamp"
    )
    
    # Relationships
    tutor: Mapped["User"] = relationship(
        "User",
        back_populates="students",
        lazy="selectin"
    )
    lessons: Mapped[list["Lesson"]] = relationship(
        "Lesson",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="selectin"
    )
    
    def __repr__(self) -> str:
        return f"<Student(id={self.id}, name={self.name}, tutor_id={self.tutor_id})>"

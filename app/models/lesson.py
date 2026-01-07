"""
Lesson model for tracking tutoring sessions.

Each lesson belongs to one student and contains session details.
"""

from datetime import datetime
from sqlalchemy import String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Lesson(Base):
    """
    Lesson model.
    
    Represents a tutoring session with a student.
    Contains date, topic, duration, and notes about the lesson.
    
    Relationships:
        - student: Many-to-one with Student model
    """
    
    __tablename__ = "lessons"
    
    # Primary key
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    
    # Foreign key to student
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="ID of the student for this lesson"
    )
    
    # Lesson details
    date: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        index=True,
        comment="Lesson date and time"
    )
    topic: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Lesson topic or subject"
    )
    duration: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
        comment="Lesson duration in minutes"
    )
    notes: Mapped[str] = mapped_column(
        Text,
        nullable=True,
        comment="Notes about the lesson (homework, progress, etc.)"
    )
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
        comment="Lesson record creation timestamp"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
        comment="Last update timestamp"
    )
    
    # Relationships
    student: Mapped["Student"] = relationship(
        "Student",
        back_populates="lessons",
        lazy="selectin"
    )
    
    def __repr__(self) -> str:
        return f"<Lesson(id={self.id}, topic={self.topic}, date={self.date}, student_id={self.student_id})>"

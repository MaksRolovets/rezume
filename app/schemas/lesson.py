"""
Pydantic schemas for Lesson model.

Defines validation rules for lesson creation, updates, and responses.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class LessonBase(BaseModel):
    """Base schema with common lesson fields."""
    date: datetime = Field(..., description="Lesson date and time")
    topic: str = Field(..., min_length=2, max_length=255, description="Lesson topic")
    duration: int = Field(default=60, ge=15, le=300, description="Duration in minutes (15-300)")
    notes: Optional[str] = Field(None, max_length=5000, description="Lesson notes")


class LessonCreate(LessonBase):
    """
    Schema for creating a new lesson.
    
    Validates lesson date, topic, and duration.
    student_id must be provided to link lesson to student.
    """
    student_id: int = Field(..., description="Student ID for this lesson")


class LessonUpdate(BaseModel):
    """
    Schema for updating lesson information.
    
    All fields are optional to allow partial updates.
    """
    date: Optional[datetime] = Field(None, description="Lesson date and time")
    topic: Optional[str] = Field(None, min_length=2, max_length=255, description="Lesson topic")
    duration: Optional[int] = Field(None, ge=15, le=300, description="Duration in minutes (15-300)")
    notes: Optional[str] = Field(None, max_length=5000, description="Lesson notes")


class LessonResponse(LessonBase):
    """
    Schema for lesson response.
    
    Returns lesson data with ID and timestamps.
    Used in API responses after creation or retrieval.
    """
    id: int = Field(..., description="Lesson ID")
    student_id: int = Field(..., description="Student ID for this lesson")
    created_at: datetime = Field(..., description="Lesson record creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    model_config = ConfigDict(from_attributes=True)

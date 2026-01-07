"""
Pydantic schemas for Student model.

Defines validation rules for student creation, updates, and responses.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class StudentBase(BaseModel):
    """Base schema with common student fields."""
    name: str = Field(..., min_length=2, max_length=255, description="Student name")
    age: Optional[int] = Field(None, ge=5, le=100, description="Student age (5-100)")
    notes: Optional[str] = Field(None, max_length=5000, description="Notes about student")


class StudentCreate(StudentBase):
    """
    Schema for creating a new student.
    
    Validates student name and optional age/notes.
    tutor_id is automatically set from authenticated user.
    """
    pass


class StudentUpdate(BaseModel):
    """
    Schema for updating student information.
    
    All fields are optional to allow partial updates.
    """
    name: Optional[str] = Field(None, min_length=2, max_length=255, description="Student name")
    age: Optional[int] = Field(None, ge=5, le=100, description="Student age (5-100)")
    notes: Optional[str] = Field(None, max_length=5000, description="Notes about student")


class StudentResponse(StudentBase):
    """
    Schema for student response.
    
    Returns student data with ID and timestamps.
    Used in API responses after creation or retrieval.
    """
    id: int = Field(..., description="Student ID")
    tutor_id: int = Field(..., description="Tutor ID who manages this student")
    created_at: datetime = Field(..., description="Student record creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    model_config = ConfigDict(from_attributes=True)

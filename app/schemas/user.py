"""
Pydantic schemas for User (Tutor) model.

Defines validation rules for user registration, login, and responses.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserBase(BaseModel):
    """Base schema with common user fields."""
    email: EmailStr = Field(..., description="User email address")
    full_name: str = Field(..., min_length=2, max_length=255, description="User full name")


class UserCreate(UserBase):
    """
    Schema for user registration.
    
    Validates email format and password strength.
    Password must be at least 8 characters.
    """
    password: str = Field(
        ...,
        min_length=8,
        max_length=100,
        description="User password (min 8 characters)"
    )


class UserLogin(BaseModel):
    """
    Schema for user login.
    
    Accepts email and password for authentication.
    """
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class UserResponse(UserBase):
    """
    Schema for user response.
    
    Returns user data without sensitive information (password).
    Used in API responses after registration or profile retrieval.
    """
    id: int = Field(..., description="User ID")
    is_active: bool = Field(..., description="Account active status")
    created_at: datetime = Field(..., description="Account creation timestamp")
    
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """
    Schema for JWT token response.
    
    Returned after successful login or token refresh.
    """
    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field(default="bearer", description="Token type")


class TokenData(BaseModel):
    """
    Schema for decoded JWT token data.
    
    Contains user information extracted from token.
    """
    user_id: Optional[int] = Field(None, description="User ID from token")
    email: Optional[str] = Field(None, description="User email from token")

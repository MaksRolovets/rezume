"""
Authentication API endpoints.

Handles user registration, login, token refresh, and profile retrieval.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, Token
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    get_current_user,
    decode_token,
)
from app.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="""
    Register a new tutor account.
    
    **Process:**
    1. Validates email format and password strength
    2. Checks if email is already registered
    3. Hashes password using bcrypt
    4. Creates user record in database
    
    **Security:**
    - Password is hashed with bcrypt (adaptive algorithm)
    - Email uniqueness is enforced at database level
    - Minimum password length: 8 characters
    
    **Returns:**
    - User profile data (without password)
    """
)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new user.
    
    Args:
        user_data: User registration data (email, password, full_name)
        db: Database session
        
    Returns:
        UserResponse: Created user data
        
    Raises:
        HTTPException 400: If email is already registered
    """
    # Check if email already exists
    result = await db.execute(
        select(User).where(User.email == user_data.email)
    )
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user with hashed password
    new_user = User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        full_name=user_data.full_name,
        is_active=True
    )
    
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    return new_user


@router.post(
    "/login",
    response_model=Token,
    summary="Login and get JWT tokens",
    description="""
    Authenticate user and receive JWT tokens.
    
    **Process:**
    1. Validates email and password
    2. Generates access token (30 min expiry)
    3. Generates refresh token (7 days expiry)
    
    **Tokens:**
    - **Access Token**: Used for API requests (short-lived)
    - **Refresh Token**: Used to get new access tokens (long-lived)
    
    **Usage:**
    ```
    Authorization: Bearer <access_token>
    ```
    
    **Returns:**
    - Access token and refresh token
    """
)
async def login(
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    """
    Login and get JWT tokens.
    
    Args:
        credentials: Login credentials (email, password)
        db: Database session
        
    Returns:
        Token: Access and refresh tokens
        
    Raises:
        HTTPException 401: If credentials are invalid
    """
    # Find user by email
    result = await db.execute(
        select(User).where(User.email == credentials.email)
    )
    user = result.scalar_one_or_none()
    
    # Verify user exists and password is correct
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if account is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )
    
    # Create tokens
    access_token = create_access_token(
        data={"sub": user.email, "user_id": user.id}
    )
    refresh_token = create_refresh_token(
        data={"sub": user.email, "user_id": user.id}
    )
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post(
    "/refresh",
    response_model=Token,
    summary="Refresh access token",
    description="""
    Get a new access token using refresh token.
    
    **Process:**
    1. Validates refresh token
    2. Generates new access token
    3. Generates new refresh token
    
    **Use Case:**
    When access token expires (after 30 minutes), use refresh token
    to get a new access token without requiring user to login again.
    
    **Returns:**
    - New access token and refresh token
    """
)
async def refresh_token(
    refresh_token: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Refresh access token.
    
    Args:
        refresh_token: JWT refresh token
        db: Database session
        
    Returns:
        Token: New access and refresh tokens
        
    Raises:
        HTTPException 401: If refresh token is invalid
    """
    # Decode and validate refresh token
    token_data = decode_token(refresh_token)
    
    # Verify user still exists
    result = await db.execute(
        select(User).where(User.id == token_data.user_id)
    )
    user = result.scalar_one_or_none()
    
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # Create new tokens
    new_access_token = create_access_token(
        data={"sub": user.email, "user_id": user.id}
    )
    new_refresh_token = create_refresh_token(
        data={"sub": user.email, "user_id": user.id}
    )
    
    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
    description="""
    Get profile information for the authenticated user.
    
    **Authentication Required:**
    Must include valid JWT token in Authorization header.
    
    **Returns:**
    - User profile data (email, name, creation date)
    """
)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user)
):
    """
    Get current user profile.
    
    Args:
        current_user: Authenticated user from JWT token
        
    Returns:
        UserResponse: User profile data
    """
    return current_user

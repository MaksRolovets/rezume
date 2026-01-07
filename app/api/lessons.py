"""
Lessons API endpoints with Redis caching.

Handles CRUD operations for lessons with automatic cache management
and WebSocket notifications.
"""

from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.database import get_db
from app.models.user import User
from app.models.student import Student
from app.models.lesson import Lesson
from app.schemas.lesson import LessonCreate, LessonUpdate, LessonResponse
from app.core.security import get_current_user
from app.core.cache import cached, invalidate_cache, get_cached, set_cached
from app.core.websocket import manager
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/lessons", tags=["Lessons"])


@router.get(
    "",
    response_model=List[LessonResponse],
    summary="Get lessons with filters",
    description="""
    Retrieve lessons with optional filtering by student and date range.
    
    **Caching:**
    - Results cached for 3 minutes
    - Cache key includes all filter parameters
    
    **Filters:**
    - student_id: Filter by specific student
    - date_from: Lessons after this date
    - date_to: Lessons before this date
    """
)
async def get_lessons(
    student_id: Optional[int] = Query(None, description="Filter by student ID"),
    date_from: Optional[datetime] = Query(None, description="Filter from date"),
    date_to: Optional[datetime] = Query(None, description="Filter to date"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get lessons with caching and filtering."""
    
    # Generate cache key
    cache_key = f"lessons:user_{current_user.id}:student_{student_id}:from_{date_from}:to_{date_to}:skip_{skip}:limit_{limit}"
    
    # Check cache
    cached_data = await get_cached(cache_key)
    if cached_data is not None:
        logger.info(f"Cache HIT for lessons (user_id={current_user.id})")
        return cached_data
    
    logger.info(f"Cache MISS for lessons (user_id={current_user.id})")
    
    # Build query
    query = (
        select(Lesson)
        .join(Student)
        .where(Student.tutor_id == current_user.id)
    )
    
    if student_id:
        query = query.where(Lesson.student_id == student_id)
    if date_from:
        query = query.where(Lesson.date >= date_from)
    if date_to:
        query = query.where(Lesson.date <= date_to)
    
    query = query.offset(skip).limit(limit).order_by(Lesson.date.desc())
    
    result = await db.execute(query)
    lessons = result.scalars().all()
    
    # Convert and cache
    lessons_data = [LessonResponse.model_validate(l).model_dump() for l in lessons]
    await set_cached(cache_key, lessons_data, ttl=180)  # 3 minutes
    
    return lessons_data


@router.post(
    "",
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new lesson",
    description="""
    Create a new lesson and send WebSocket notification.
    
    **WebSocket Notification:**
    - Sends real-time notification to tutor
    - Includes lesson details
    
    **Cache Invalidation:**
    - Invalidates lesson caches
    - Invalidates student statistics
    """
)
async def create_lesson(
    lesson_data: LessonCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create lesson with WebSocket notification."""
    
    # Verify student ownership
    result = await db.execute(
        select(Student).where(
            Student.id == lesson_data.student_id,
            Student.tutor_id == current_user.id
        )
    )
    student = result.scalar_one_or_none()
    
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )
    
    # Create lesson
    new_lesson = Lesson(
        student_id=lesson_data.student_id,
        date=lesson_data.date,
        topic=lesson_data.topic,
        duration=lesson_data.duration,
        notes=lesson_data.notes
    )
    
    db.add(new_lesson)
    await db.commit()
    await db.refresh(new_lesson)
    
    # Invalidate caches
    await invalidate_cache("lessons")
    await invalidate_cache(f"student_stats:{lesson_data.student_id}")
    
    # Send WebSocket notification
    await manager.send_lesson_notification(
        user_id=current_user.id,
        lesson_data={
            "id": new_lesson.id,
            "topic": new_lesson.topic,
            "date": new_lesson.date.isoformat(),
            "student_name": student.name
        }
    )
    
    logger.info(f"Created lesson {new_lesson.id}, sent WebSocket notification")
    
    return new_lesson


@router.put("/{lesson_id}", response_model=LessonResponse)
async def update_lesson(
    lesson_id: int,
    lesson_data: LessonUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update lesson."""
    
    # Find lesson and verify ownership
    result = await db.execute(
        select(Lesson)
        .join(Student)
        .where(
            Lesson.id == lesson_id,
            Student.tutor_id == current_user.id
        )
    )
    lesson = result.scalar_one_or_none()
    
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )
    
    # Update fields
    update_data = lesson_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(lesson, field, value)
    
    await db.commit()
    await db.refresh(lesson)
    
    # Invalidate caches
    await invalidate_cache("lessons")
    await invalidate_cache(f"student_stats:{lesson.student_id}")
    
    return lesson


@router.delete("/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lesson(
    lesson_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete lesson."""
    
    result = await db.execute(
        select(Lesson)
        .join(Student)
        .where(
            Lesson.id == lesson_id,
            Student.tutor_id == current_user.id
        )
    )
    lesson = result.scalar_one_or_none()
    
    if not lesson:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lesson not found"
        )
    
    student_id = lesson.student_id
    await db.delete(lesson)
    await db.commit()
    
    # Invalidate caches
    await invalidate_cache("lessons")
    await invalidate_cache(f"student_stats:{student_id}")
    
    return None

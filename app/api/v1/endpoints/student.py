"""
app/api/v1/endpoints/student.py
---------------------------------
Authenticated student endpoints:
- purchased courses dashboard
- course progress view
- mark lesson complete
"""
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.all_models import User
from app.schemas.schemas import (
    CourseProgressResponse,
    MarkLessonCompleteRequest,
    PurchasedCourseItem,
)
from app.services.course_service import CourseService

router = APIRouter(prefix="/student", tags=["Student"])


@router.get("/courses", response_model=list[PurchasedCourseItem])
async def my_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List courses the authenticated user has purchased.
    Includes aggregate completion percentage for each course.
    """
    service = CourseService(db)
    return await service.get_purchased_courses(current_user.id)


@router.get("/courses/{course_id}/progress", response_model=CourseProgressResponse)
async def course_progress(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Detailed progress view for a course.
    Returns per-section, per-lesson completion status.
    Returns 403 if user hasn't purchased this course.
    """
    service = CourseService(db)
    return await service.get_course_progress(current_user.id, course_id)


@router.post("/courses/{course_id}/lessons/complete", status_code=200)
async def mark_lesson_complete(
    course_id: UUID,
    payload: MarkLessonCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Mark a lesson as completed.
    Also updates the aggregate course progress percentage.
    Idempotent — marking an already-completed lesson is a no-op.
    """
    service = CourseService(db)
    return await service.mark_lesson_complete(current_user.id, course_id, payload)
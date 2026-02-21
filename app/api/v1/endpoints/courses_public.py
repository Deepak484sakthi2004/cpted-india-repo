"""
app/api/v1/endpoints/courses_public.py
----------------------------------------
Public course browsing endpoints.
No authentication required. Content gated at lesson level.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.db.session import get_db
from app.models.all_models import User
from app.schemas.schemas import CourseDetail, CourseSummary
from app.services.course_service import CourseService

router = APIRouter(prefix="/courses", tags=["Courses (Public)"])


@router.get("", response_model=list[CourseSummary])
async def list_courses(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    List all published courses.
    Publicly accessible — no auth required.
    """
    service = CourseService(db)
    courses = await service.list_published_courses(limit=limit, offset=offset)
    return [
        CourseSummary(
            id=c.id,
            title=c.title,
            slug=c.slug,
            short_description=c.short_description,
            thumbnail_url=c.thumbnail_url,
            price=float(c.price),
            currency=c.currency,
            instructor_name=c.instructor_name,
            total_duration_minutes=c.total_duration_minutes,
        )
        for c in courses
    ]


@router.get("/{slug}", response_model=CourseDetail)
async def get_course_detail(
    slug: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Detailed course view with sections and lessons.
    - Unauthenticated: lesson content_url is hidden, preview lessons shown.
    - Authenticated + purchased: full content_url exposed.
    """
    service = CourseService(db)
    user_id = current_user.id if current_user else None
    return await service.get_course_detail(slug, user_id=user_id)
"""
app/repositories/course_repository.py
--------------------------------------
Course, section, and lesson queries.
Uses joinedload to avoid N+1 in course detail queries.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.all_models import Course, CourseSection, Lesson
from app.repositories.base import BaseRepository


class CourseRepository(BaseRepository[Course]):
    def __init__(self, db: AsyncSession):
        super().__init__(Course, db)

    async def list_published(self, limit: int = 20, offset: int = 0) -> list[Course]:
        result = await self.db.execute(
            select(Course)
            .where(Course.is_published == True)
            .order_by(Course.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_by_slug_with_sections(self, slug: str) -> Optional[Course]:
        """
        Single query with eager-loaded sections and lessons.
        Avoids N+1: sections + lessons loaded in 2 additional queries via selectinload.
        """
        result = await self.db.execute(
            select(Course)
            .where(Course.slug == slug, Course.is_published == True)
            .options(
                selectinload(Course.sections).selectinload(CourseSection.lessons)
            )
        )
        return result.scalar_one_or_none()

    async def get_with_sections(self, course_id: UUID) -> Optional[Course]:
        result = await self.db.execute(
            select(Course)
            .where(Course.id == course_id)
            .options(
                selectinload(Course.sections).selectinload(CourseSection.lessons)
            )
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Course]:
        result = await self.db.execute(
            select(Course).where(Course.slug == slug)
        )
        return result.scalar_one_or_none()

    async def count_total_lessons(self, course_id: UUID) -> int:
        """Count all lessons in a course for progress denominator."""
        from sqlalchemy import func
        result = await self.db.execute(
            select(func.count(Lesson.id))
            .join(CourseSection, Lesson.section_id == CourseSection.id)
            .where(CourseSection.course_id == course_id)
        )
        return result.scalar_one() or 0
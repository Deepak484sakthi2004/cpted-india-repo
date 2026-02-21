"""
app/repositories/progress_repository.py
-----------------------------------------
Progress tracking queries.

Performance strategy:
- UserCourseProgress stores denormalised completion_pct
  → dashboard queries are O(1) per course
- UserLessonProgress is the source of truth
  → only queried when opening a specific course
- No N+1: section/lesson progress joined in one query
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.all_models import (
    CourseSection,
    Lesson,
    UserCourseProgress,
    UserLessonProgress,
)
from app.repositories.base import BaseRepository


class ProgressRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Course-level progress
    # ------------------------------------------------------------------

    async def get_course_progress(
        self, user_id: UUID, course_id: UUID
    ) -> Optional[UserCourseProgress]:
        result = await self.db.execute(
            select(UserCourseProgress).where(
                UserCourseProgress.user_id == user_id,
                UserCourseProgress.course_id == course_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_all_course_progress(
        self, user_id: UUID
    ) -> list[UserCourseProgress]:
        result = await self.db.execute(
            select(UserCourseProgress).where(
                UserCourseProgress.user_id == user_id
            )
        )
        return list(result.scalars().all())

    async def init_course_progress(
        self, user_id: UUID, course_id: UUID, total_lessons: int
    ) -> UserCourseProgress:
        """Called when user first accesses a course they purchased."""
        progress = UserCourseProgress(
            user_id=user_id,
            course_id=course_id,
            total_lessons=total_lessons,
            completed_lessons=0,
            completion_pct=0.0,
        )
        self.db.add(progress)
        await self.db.flush()
        return progress

    async def recalculate_course_progress(
        self, user_id: UUID, course_id: UUID
    ) -> Optional[UserCourseProgress]:
        """
        Recount completed lessons and update the aggregate row.
        Called after every lesson completion.
        Single query — no Python-side counting.
        """
        # Count completed lessons for this user/course
        count_result = await self.db.execute(
            select(func.count(UserLessonProgress.id)).where(
                UserLessonProgress.user_id == user_id,
                UserLessonProgress.course_id == course_id,
                UserLessonProgress.is_completed == True,
            )
        )
        completed = count_result.scalar_one() or 0

        progress = await self.get_course_progress(user_id, course_id)
        if not progress:
            return None

        total = progress.total_lessons
        pct = round((completed / total * 100), 2) if total > 0 else 0.0

        progress.completed_lessons = completed
        progress.completion_pct = pct

        from datetime import datetime, timezone
        progress.last_accessed_at = datetime.now(timezone.utc)

        if pct >= 100.0 and not progress.completed_at:
            progress.completed_at = datetime.now(timezone.utc)

        await self.db.flush()
        return progress

    # ------------------------------------------------------------------
    # Lesson-level progress
    # ------------------------------------------------------------------

    async def get_lesson_progress(
        self, user_id: UUID, lesson_id: UUID
    ) -> Optional[UserLessonProgress]:
        result = await self.db.execute(
            select(UserLessonProgress).where(
                UserLessonProgress.user_id == user_id,
                UserLessonProgress.lesson_id == lesson_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_lessons_progress_for_course(
        self, user_id: UUID, course_id: UUID
    ) -> list[UserLessonProgress]:
        """
        All lesson progress rows for a user/course.
        Used to build the detailed progress view.
        Single query — not one-per-lesson.
        """
        result = await self.db.execute(
            select(UserLessonProgress).where(
                UserLessonProgress.user_id == user_id,
                UserLessonProgress.course_id == course_id,
            )
        )
        return list(result.scalars().all())

    async def mark_lesson_complete(
        self,
        user_id: UUID,
        lesson_id: UUID,
        course_id: UUID,
        watch_time_seconds: int = 0,
    ) -> UserLessonProgress:
        from datetime import datetime, timezone

        existing = await self.get_lesson_progress(user_id, lesson_id)
        if existing:
            existing.is_completed = True
            existing.completed_at = datetime.now(timezone.utc)
            existing.watch_time_seconds = max(
                existing.watch_time_seconds, watch_time_seconds
            )
            await self.db.flush()
            return existing

        progress = UserLessonProgress(
            user_id=user_id,
            lesson_id=lesson_id,
            course_id=course_id,
            is_completed=True,
            completed_at=datetime.now(timezone.utc),
            watch_time_seconds=watch_time_seconds,
        )
        self.db.add(progress)
        await self.db.flush()
        return progress
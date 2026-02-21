"""
app/services/course_service.py
--------------------------------
Course access and progress tracking business logic.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AccessDeniedError, NotFoundError
from app.core.logging import get_logger
from app.repositories.course_repository import CourseRepository
from app.repositories.payment_repository import PurchaseRepository
from app.repositories.progress_repository import ProgressRepository
from app.schemas.schemas import (
    CourseDetail,
    CourseProgressResponse,
    LessonDetail,
    LessonProgressItem,
    MarkLessonCompleteRequest,
    PurchasedCourseItem,
    SectionDetail,
    SectionProgressItem,
)

logger = get_logger(__name__)


class CourseService:
    def __init__(self, db: AsyncSession):
        self.course_repo = CourseRepository(db)
        self.purchase_repo = PurchaseRepository(db)
        self.progress_repo = ProgressRepository(db)

    async def list_published_courses(
        self, limit: int = 20, offset: int = 0
    ):
        return await self.course_repo.list_published(limit=limit, offset=offset)

    async def get_course_detail(self, slug: str, user_id: UUID | None = None):
        """
        Public: returns course without content_url on lessons.
        Authenticated + purchased: includes content_url.
        """
        course = await self.course_repo.get_by_slug_with_sections(slug)
        if not course:
            raise NotFoundError("Course", slug)

        is_owner = False
        if user_id:
            is_owner = await self.purchase_repo.exists(user_id, course.id)

        # Build response — hide content_url unless user owns the course
        sections = []
        for section in course.sections:
            lessons = [
                LessonDetail(
                    id=lesson.id,
                    title=lesson.title,
                    description=lesson.description,
                    lesson_type=lesson.lesson_type,
                    duration_minutes=lesson.duration_minutes,
                    order=lesson.order,
                    is_preview=lesson.is_preview,
                    content_url=(
                        lesson.content_url
                        if (is_owner or lesson.is_preview)
                        else None
                    ),
                )
                for lesson in section.lessons
            ]
            sections.append(
                SectionDetail(
                    id=section.id,
                    title=section.title,
                    description=section.description,
                    order=section.order,
                    lessons=lessons,
                )
            )

        return CourseDetail(
            id=course.id,
            title=course.title,
            slug=course.slug,
            description=course.description,
            short_description=course.short_description,
            thumbnail_url=course.thumbnail_url,
            price=float(course.price),
            currency=course.currency,
            instructor_name=course.instructor_name,
            total_duration_minutes=course.total_duration_minutes,
            sections=sections,
        )

    async def get_purchased_courses(self, user_id: UUID) -> list[PurchasedCourseItem]:
        """
        Dashboard: list courses the user has purchased with aggregate progress.
        No N+1: purchases + courses loaded in one query, progress in another.
        """
        purchases = await self.purchase_repo.get_by_user(user_id)
        if not purchases:
            return []

        all_progress = await self.progress_repo.get_all_course_progress(user_id)
        progress_map = {p.course_id: p for p in all_progress}

        result = []
        for purchase in purchases:
            course = purchase.course
            prog = progress_map.get(course.id)
            completion_pct = float(prog.completion_pct) if prog else 0.0

            from app.schemas.schemas import CourseSummary
            result.append(
                PurchasedCourseItem(
                    course=CourseSummary(
                        id=course.id,
                        title=course.title,
                        slug=course.slug,
                        short_description=course.short_description,
                        thumbnail_url=course.thumbnail_url,
                        price=float(course.price),
                        currency=course.currency,
                        instructor_name=course.instructor_name,
                        total_duration_minutes=course.total_duration_minutes,
                    ),
                    purchased_at=purchase.purchased_at,
                    completion_pct=completion_pct,
                )
            )
        return result

    async def get_course_progress(
        self, user_id: UUID, course_id: UUID
    ) -> CourseProgressResponse:
        """
        Detailed per-section, per-lesson progress view.
        Strategy:
        1. Load course with all sections/lessons (2 queries via selectinload)
        2. Load all user's lesson progress for this course (1 query)
        3. Build response in Python — O(lessons) with dict lookup
        Total: 3 queries regardless of course size.
        """
        # Verify ownership
        owned = await self.purchase_repo.exists(user_id, course_id)
        if not owned:
            raise AccessDeniedError("You do not own this course")

        course = await self.course_repo.get_with_sections(course_id)
        if not course:
            raise NotFoundError("Course", course_id)

        # Aggregate progress
        agg_progress = await self.progress_repo.get_course_progress(user_id, course_id)

        # All lesson progress in 1 query
        lesson_progress_list = await self.progress_repo.get_lessons_progress_for_course(
            user_id, course_id
        )
        completed_lesson_ids = {
            lp.lesson_id for lp in lesson_progress_list if lp.is_completed
        }
        completed_at_map = {
            lp.lesson_id: lp.completed_at
            for lp in lesson_progress_list
            if lp.is_completed
        }

        # Build section progress (pure Python dict operations — fast)
        section_items = []
        for section in course.sections:
            lesson_items = []
            for lesson in section.lessons:
                lesson_items.append(
                    LessonProgressItem(
                        lesson_id=lesson.id,
                        lesson_title=lesson.title,
                        is_completed=lesson.id in completed_lesson_ids,
                        completed_at=completed_at_map.get(lesson.id),
                    )
                )
            section_items.append(
                SectionProgressItem(
                    section_id=section.id,
                    section_title=section.title,
                    lessons=lesson_items,
                    completed=sum(1 for li in lesson_items if li.is_completed),
                    total=len(lesson_items),
                )
            )

        return CourseProgressResponse(
            course_id=course.id,
            course_title=course.title,
            completion_pct=float(agg_progress.completion_pct) if agg_progress else 0.0,
            completed_lessons=agg_progress.completed_lessons if agg_progress else 0,
            total_lessons=agg_progress.total_lessons if agg_progress else 0,
            last_accessed_at=agg_progress.last_accessed_at if agg_progress else None,
            completed_at=agg_progress.completed_at if agg_progress else None,
            sections=section_items,
        )

    async def mark_lesson_complete(
        self,
        user_id: UUID,
        course_id: UUID,
        payload: MarkLessonCompleteRequest,
    ) -> dict:
        """
        Mark a lesson complete and update aggregate course progress.
        Two DB operations: upsert lesson progress + update course aggregate.
        """
        # Verify ownership
        owned = await self.purchase_repo.exists(user_id, course_id)
        if not owned:
            raise AccessDeniedError("You do not own this course")

        await self.progress_repo.mark_lesson_complete(
            user_id=user_id,
            lesson_id=payload.lesson_id,
            course_id=course_id,
            watch_time_seconds=payload.watch_time_seconds,
        )

        # Recalculate aggregate
        updated = await self.progress_repo.recalculate_course_progress(
            user_id, course_id
        )

        logger.info(
            "lesson_marked_complete",
            user_id=str(user_id),
            lesson_id=str(payload.lesson_id),
            completion_pct=float(updated.completion_pct) if updated else 0,
        )

        return {
            "message": "Lesson marked as complete",
            "completion_pct": float(updated.completion_pct) if updated else 0.0,
        }
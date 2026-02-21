"""
app/repositories/admin_repository.py
--------------------------------------
DB queries for admin operations.
"""
import secrets
import string
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.all_models import (
    Course,
    ManualRegistration,
    Payment,
    Purchase,
    RegistrationKey,
    User,
    UserCourseProgress,
    UserLessonProgress,
    Lesson,
    CourseSection,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AdminUserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_users(
        self, limit: int = 50, offset: int = 0, search: Optional[str] = None
    ) -> list[User]:
        q = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        if search:
            q = q.where(
                User.email.ilike(f"%{search}%") | User.full_name.ilike(f"%{search}%")
            )
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def get_user_with_purchases(self, user_id: UUID) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.purchases).selectinload(Purchase.course))
        )
        return result.scalar_one_or_none()

    async def count_users(self, active_only: bool = False) -> int:
        q = select(func.count(User.id))
        if active_only:
            q = q.where(User.is_active == True)
        result = await self.db.execute(q)
        return result.scalar_one() or 0

    async def count_pending_signups(self) -> int:
        result = await self.db.execute(
            select(func.count(User.id)).where(User.signup_allowed == True)
        )
        return result.scalar_one() or 0

    async def create_user_direct(
        self,
        email: str,
        full_name: str,
        hashed_password: str,
        role: str = "student",
    ) -> User:
        user = User(
            email=email.lower(),
            full_name=full_name,
            hashed_password=hashed_password,
            role=role,
            is_active=True,
            signup_allowed=False,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update_user(self, user: User, **fields) -> User:
        for k, v in fields.items():
            if v is not None:
                setattr(user, k, v)
        await self.db.flush()
        return user


class AdminEnrollmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Purchases (gateway-based)
    # ------------------------------------------------------------------

    async def get_purchase(self, user_id: UUID, course_id: UUID) -> Optional[Purchase]:
        result = await self.db.execute(
            select(Purchase).where(
                Purchase.user_id == user_id,
                Purchase.course_id == course_id,
            )
        )
        return result.scalar_one_or_none()

    async def create_purchase(
        self, user_id: UUID, course_id: UUID, amount_paid: float, currency: str
    ) -> Purchase:
        p = Purchase(
            user_id=user_id,
            course_id=course_id,
            amount_paid=amount_paid,
            currency=currency,
        )
        self.db.add(p)
        await self.db.flush()
        return p

    async def delete_purchase(self, purchase: Purchase) -> None:
        await self.db.delete(purchase)
        await self.db.flush()

    # ------------------------------------------------------------------
    # Manual registrations
    # ------------------------------------------------------------------

    async def get_manual_registration(
        self, user_id: UUID, course_id: UUID
    ) -> Optional[ManualRegistration]:
        result = await self.db.execute(
            select(ManualRegistration).where(
                ManualRegistration.user_id == user_id,
                ManualRegistration.course_id == course_id,
                ManualRegistration.status != "cancelled",
            )
        )
        return result.scalar_one_or_none()

    async def get_manual_registration_by_id(
        self, registration_id: UUID
    ) -> Optional[ManualRegistration]:
        result = await self.db.execute(
            select(ManualRegistration)
            .where(ManualRegistration.id == registration_id)
            .options(
                selectinload(ManualRegistration.user),
                selectinload(ManualRegistration.course),
            )
        )
        return result.scalar_one_or_none()

    async def list_manual_registrations(
        self,
        course_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ManualRegistration]:
        q = (
            select(ManualRegistration)
            .options(
                selectinload(ManualRegistration.user),
                selectinload(ManualRegistration.course),
            )
            .order_by(ManualRegistration.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if course_id:
            q = q.where(ManualRegistration.course_id == course_id)
        if user_id:
            q = q.where(ManualRegistration.user_id == user_id)
        if status:
            q = q.where(ManualRegistration.status == status)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def create_manual_registration(
        self,
        user_id: UUID,
        course_id: UUID,
        admin_id: UUID,
        registration_type: str = "manual",
        notes: Optional[str] = None,
        key_used: Optional[str] = None,
    ) -> ManualRegistration:
        reg = ManualRegistration(
            user_id=user_id,
            course_id=course_id,
            admin_id=admin_id,
            registration_type=registration_type,
            status="active",
            notes=notes,
            registration_key_used=key_used,
        )
        self.db.add(reg)
        await self.db.flush()
        await self.db.refresh(reg)
        return reg

    async def cancel_registration(
        self,
        reg: ManualRegistration,
        cancelled_by: UUID,
        reason: Optional[str] = None,
    ) -> ManualRegistration:
        reg.status = "cancelled"
        reg.cancelled_at = _utcnow()
        reg.cancelled_by = cancelled_by
        reg.cancel_reason = reason
        await self.db.flush()
        return reg

    async def complete_registration(
        self, reg: ManualRegistration, notes: Optional[str] = None
    ) -> ManualRegistration:
        reg.status = "completed"
        if notes:
            reg.notes = (reg.notes or "") + f"\n[Admin complete]: {notes}"
        await self.db.flush()
        return reg

    # ------------------------------------------------------------------
    # All enrollments view (gateway + manual combined)
    # ------------------------------------------------------------------

    async def get_all_enrollments(
        self, limit: int = 100, offset: int = 0
    ) -> list[dict]:
        """
        Union of gateway purchases and manual registrations.
        Returns dicts with normalized fields.
        """
        purchases = await self.db.execute(
            select(Purchase, User, Course)
            .join(User, Purchase.user_id == User.id)
            .join(Course, Purchase.course_id == Course.id)
            .order_by(Purchase.purchased_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = []
        for purchase, user, course in purchases:
            rows.append({
                "user_id": user.id,
                "user_email": user.email,
                "user_full_name": user.full_name,
                "course_id": course.id,
                "course_title": course.title,
                "source": "gateway",
                "status": "active",
                "enrolled_at": purchase.purchased_at,
            })
        return rows


class AdminKeyRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _generate_key(self) -> str:
        """Generate a secure, human-readable registration key."""
        alphabet = string.ascii_uppercase + string.digits
        # Format: XXXX-XXXX-XXXX-XXXX
        parts = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(4)]
        return "-".join(parts)

    async def create_keys(
        self,
        course_id: UUID,
        created_by: UUID,
        count: int = 1,
        batch_label: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        notes: Optional[str] = None,
    ) -> list[RegistrationKey]:
        import uuid as _uuid
        batch_id = batch_label or f"batch_{_uuid.uuid4().hex[:8]}"
        keys = []
        for _ in range(count):
            key = RegistrationKey(
                key=self._generate_key(),
                course_id=course_id,
                created_by=created_by,
                batch_id=batch_id,
                expires_at=expires_at,
                notes=notes,
            )
            self.db.add(key)
            keys.append(key)
        await self.db.flush()
        for k in keys:
            await self.db.refresh(k)
        return keys

    async def get_by_key(self, key: str) -> Optional[RegistrationKey]:
        result = await self.db.execute(
            select(RegistrationKey)
            .where(RegistrationKey.key == key.upper())
            .options(selectinload(RegistrationKey.course))
        )
        return result.scalar_one_or_none()

    async def list_keys(
        self,
        course_id: Optional[UUID] = None,
        batch_id: Optional[str] = None,
        is_used: Optional[bool] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[RegistrationKey]:
        q = (
            select(RegistrationKey)
            .options(selectinload(RegistrationKey.course))
            .order_by(RegistrationKey.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if course_id:
            q = q.where(RegistrationKey.course_id == course_id)
        if batch_id:
            q = q.where(RegistrationKey.batch_id == batch_id)
        if is_used is not None:
            q = q.where(RegistrationKey.is_used == is_used)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def mark_used(
        self, key: RegistrationKey, used_by: UUID
    ) -> RegistrationKey:
        key.is_used = True
        key.used_by = used_by
        key.used_at = _utcnow()
        await self.db.flush()
        return key


class AdminProgressRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all_lessons_for_course(self, course_id: UUID) -> list[Lesson]:
        result = await self.db.execute(
            select(Lesson)
            .join(CourseSection, Lesson.section_id == CourseSection.id)
            .where(CourseSection.course_id == course_id)
            .order_by(CourseSection.order, Lesson.order)
        )
        return list(result.scalars().all())

    async def upsert_lesson_progress(
        self,
        user_id: UUID,
        lesson_id: UUID,
        course_id: UUID,
        is_completed: bool,
        watch_time_seconds: int = 0,
    ) -> UserLessonProgress:
        result = await self.db.execute(
            select(UserLessonProgress).where(
                UserLessonProgress.user_id == user_id,
                UserLessonProgress.lesson_id == lesson_id,
            )
        )
        existing = result.scalar_one_or_none()

        now = _utcnow()
        if existing:
            existing.is_completed = is_completed
            existing.completed_at = now if is_completed else None
            existing.watch_time_seconds = watch_time_seconds
            await self.db.flush()
            return existing

        progress = UserLessonProgress(
            user_id=user_id,
            lesson_id=lesson_id,
            course_id=course_id,
            is_completed=is_completed,
            completed_at=now if is_completed else None,
            watch_time_seconds=watch_time_seconds,
        )
        self.db.add(progress)
        await self.db.flush()
        return progress

    async def set_completed_lessons(
        self,
        user_id: UUID,
        course_id: UUID,
        completed_lesson_ids: list[UUID],
    ) -> UserCourseProgress:
        """
        Bulk-set lesson progress — mark given lessons complete, all others incomplete.
        Recalculates course aggregate in one pass.
        """
        all_lessons = await self.get_all_lessons_for_course(course_id)
        completed_set = set(completed_lesson_ids)

        for lesson in all_lessons:
            await self.upsert_lesson_progress(
                user_id=user_id,
                lesson_id=lesson.id,
                course_id=course_id,
                is_completed=lesson.id in completed_set,
            )

        # Recalculate aggregate
        total = len(all_lessons)
        completed = len(completed_set & {l.id for l in all_lessons})
        pct = round(completed / total * 100, 2) if total > 0 else 0.0

        result = await self.db.execute(
            select(UserCourseProgress).where(
                UserCourseProgress.user_id == user_id,
                UserCourseProgress.course_id == course_id,
            )
        )
        prog = result.scalar_one_or_none()

        now = _utcnow()
        if prog:
            prog.completed_lessons = completed
            prog.total_lessons = total
            prog.completion_pct = pct
            prog.last_accessed_at = now
            prog.completed_at = now if pct >= 100.0 else None
        else:
            prog = UserCourseProgress(
                user_id=user_id,
                course_id=course_id,
                total_lessons=total,
                completed_lessons=completed,
                completion_pct=pct,
                last_accessed_at=now,
                completed_at=now if pct >= 100.0 else None,
            )
            self.db.add(prog)

        await self.db.flush()
        return prog

    async def get_dashboard_stats(self) -> dict:
        total_users = (await self.db.execute(select(func.count(User.id)))).scalar_one()
        active_users = (await self.db.execute(
            select(func.count(User.id)).where(User.is_active == True)
        )).scalar_one()
        pending_signups = (await self.db.execute(
            select(func.count(User.id)).where(User.signup_allowed == True)
        )).scalar_one()
        total_courses = (await self.db.execute(select(func.count(Course.id)))).scalar_one()
        published_courses = (await self.db.execute(
            select(func.count(Course.id)).where(Course.is_published == True)
        )).scalar_one()
        total_purchases = (await self.db.execute(select(func.count(Purchase.id)))).scalar_one()
        manual_enrollments = (await self.db.execute(
            select(func.count(ManualRegistration.id)).where(
                ManualRegistration.status != "cancelled"
            )
        )).scalar_one()
        revenue_result = (await self.db.execute(
            select(func.sum(Purchase.amount_paid))
        )).scalar_one()

        return {
            "total_users": total_users or 0,
            "active_users": active_users or 0,
            "total_courses": total_courses or 0,
            "published_courses": published_courses or 0,
            "total_enrollments": (total_purchases or 0) + (manual_enrollments or 0),
            "manual_enrollments": manual_enrollments or 0,
            "gateway_enrollments": total_purchases or 0,
            "total_revenue": float(revenue_result or 0),
            "pending_signups": pending_signups or 0,
        }
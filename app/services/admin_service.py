"""
app/services/admin_service.py
------------------------------
Admin business logic.
Handles: user creation, manual enrollment, key management, progress overrides.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.all_models import ManualRegistration, RegistrationKey, User
from app.repositories.admin_repository import (
    AdminEnrollmentRepository,
    AdminKeyRepository,
    AdminProgressRepository,
    AdminUserRepository,
)
from app.repositories.course_repository import CourseRepository
from app.repositories.progress_repository import ProgressRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin_schemas import (
    AdminBulkEnrollRequest,
    AdminCancelEnrollmentRequest,
    AdminCompleteEnrollmentRequest,
    AdminCreateKeyRequest,
    AdminCreateUserRequest,
    AdminEnrollUserRequest,
    AdminProgressOverrideResponse,
    AdminRedeemKeyRequest,
    AdminSwitchToManualRequest,
    AdminUpdateCourseProgressRequest,
    AdminUpdateLessonProgressRequest,
    AdminUpdateUserRequest,
    ManualRegistrationResponse,
    RegistrationKeyResponse,
)

logger = get_logger(__name__)


def _utcnow():
    return datetime.now(timezone.utc)


def _reg_response(reg: ManualRegistration) -> ManualRegistrationResponse:
    return ManualRegistrationResponse(
        id=reg.id,
        user_id=reg.user_id,
        user_email=reg.user.email if reg.user else "",
        user_full_name=reg.user.full_name if reg.user else "",
        course_id=reg.course_id,
        course_title=reg.course.title if reg.course else "",
        registration_type=reg.registration_type,
        status=reg.status,
        notes=reg.notes,
        admin_id=reg.admin_id,
        created_at=reg.created_at,
        updated_at=reg.updated_at,
        cancelled_at=reg.cancelled_at,
        cancel_reason=reg.cancel_reason,
    )


def _key_response(key: RegistrationKey) -> RegistrationKeyResponse:
    return RegistrationKeyResponse(
        id=key.id,
        key=key.key,
        course_id=key.course_id,
        course_title=key.course.title if key.course else "",
        batch_id=key.batch_id,
        is_used=key.is_used,
        used_by=key.used_by,
        used_at=key.used_at,
        expires_at=key.expires_at,
        notes=key.notes,
        created_at=key.created_at,
    )


class AdminUserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.admin_user_repo = AdminUserRepository(db)
        self.user_repo = UserRepository(db)

    async def list_users(self, limit: int, offset: int, search: Optional[str] = None):
        return await self.admin_user_repo.list_users(limit=limit, offset=offset, search=search)

    async def get_user_detail(self, user_id: UUID):
        user = await self.admin_user_repo.get_user_with_purchases(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        return user

    async def create_user(self, payload: AdminCreateUserRequest, admin_id: UUID) -> User:
        """
        Create a fully active user directly — bypasses the payment flow.
        Used for: internal staff, beta users, offline-paid students.
        """
        existing = await self.user_repo.get_by_email(payload.email)
        if existing:
            raise ConflictError(f"User with email '{payload.email}' already exists")

        user = await self.admin_user_repo.create_user_direct(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        logger.info("admin_user_created", admin_id=str(admin_id), new_user_id=str(user.id), email=payload.email)
        return user

    async def update_user(self, user_id: UUID, payload: AdminUpdateUserRequest, admin_id: UUID) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", user_id)

        updates = payload.model_dump(exclude_none=True)
        if "password" in updates:
            updates["hashed_password"] = hash_password(updates.pop("password"))

        user = await self.admin_user_repo.update_user(user, **updates)
        logger.info("admin_user_updated", admin_id=str(admin_id), user_id=str(user_id), fields=list(updates.keys()))
        return user


class AdminEnrollmentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.enroll_repo = AdminEnrollmentRepository(db)
        self.user_repo = UserRepository(db)
        self.course_repo = CourseRepository(db)
        self.progress_repo = ProgressRepository(db)

    async def _ensure_course_progress(self, user_id: UUID, course_id: UUID):
        """Init progress row if it doesn't exist."""
        existing = await self.progress_repo.get_course_progress(user_id, course_id)
        if not existing:
            total = await self.course_repo.count_total_lessons(course_id)
            await self.progress_repo.init_course_progress(user_id, course_id, total)

    async def enroll_user(
        self, payload: AdminEnrollUserRequest, admin_id: UUID
    ) -> ManualRegistrationResponse:
        user = await self.user_repo.get_by_id(payload.user_id)
        if not user:
            raise NotFoundError("User", payload.user_id)

        course = await self.course_repo.get_by_id(payload.course_id)
        if not course:
            raise NotFoundError("Course", payload.course_id)

        # Check not already enrolled
        existing_reg = await self.enroll_repo.get_manual_registration(payload.user_id, payload.course_id)
        existing_purchase = await self.enroll_repo.get_purchase(payload.user_id, payload.course_id)
        if existing_reg or existing_purchase:
            raise ConflictError(f"User '{user.email}' is already enrolled in '{course.title}'")

        # Create purchase record (gives access) + manual registration (audit trail)
        await self.enroll_repo.create_purchase(
            user_id=payload.user_id,
            course_id=payload.course_id,
            amount_paid=0.0,
            currency=course.currency,
        )
        reg = await self.enroll_repo.create_manual_registration(
            user_id=payload.user_id,
            course_id=payload.course_id,
            admin_id=admin_id,
            registration_type=payload.registration_type,
            notes=payload.notes,
        )
        await self._ensure_course_progress(payload.user_id, payload.course_id)

        # Load relationships for response
        reg = await self.enroll_repo.get_manual_registration_by_id(reg.id)

        logger.info("admin_enrolled_user", admin_id=str(admin_id),
                    user_id=str(payload.user_id), course_id=str(payload.course_id))
        return _reg_response(reg)

    async def bulk_enroll(
        self, payload: AdminBulkEnrollRequest, admin_id: UUID
    ) -> dict:
        course = await self.course_repo.get_by_id(payload.course_id)
        if not course:
            raise NotFoundError("Course", payload.course_id)

        enrolled, skipped = [], []
        for user_id in payload.user_ids:
            user = await self.user_repo.get_by_id(user_id)
            if not user:
                skipped.append({"user_id": str(user_id), "reason": "user not found"})
                continue

            existing = await self.enroll_repo.get_manual_registration(user_id, payload.course_id)
            existing_p = await self.enroll_repo.get_purchase(user_id, payload.course_id)
            if existing or existing_p:
                skipped.append({"user_id": str(user_id), "reason": "already enrolled"})
                continue

            await self.enroll_repo.create_purchase(user_id, payload.course_id, 0.0, course.currency)
            await self.enroll_repo.create_manual_registration(
                user_id=user_id, course_id=payload.course_id,
                admin_id=admin_id, registration_type=payload.registration_type,
                notes=payload.notes,
            )
            await self._ensure_course_progress(user_id, payload.course_id)
            enrolled.append(str(user_id))

        logger.info("admin_bulk_enroll", admin_id=str(admin_id),
                    enrolled=len(enrolled), skipped=len(skipped))
        return {"enrolled": len(enrolled), "skipped": skipped, "enrolled_user_ids": enrolled}

    async def cancel_enrollment(
        self, user_id: UUID, course_id: UUID,
        payload: AdminCancelEnrollmentRequest, admin_id: UUID
    ) -> dict:
        """
        Cancel enrollment — removes purchase access and marks registration cancelled.
        """
        purchase = await self.enroll_repo.get_purchase(user_id, course_id)
        if purchase:
            await self.enroll_repo.delete_purchase(purchase)

        reg = await self.enroll_repo.get_manual_registration(user_id, course_id)
        if reg:
            await self.enroll_repo.cancel_registration(reg, cancelled_by=admin_id, reason=payload.reason)
        elif not purchase:
            raise NotFoundError("Enrollment for this user/course combination")

        logger.info("admin_cancelled_enrollment", admin_id=str(admin_id),
                    user_id=str(user_id), course_id=str(course_id))
        return {"message": "Enrollment cancelled successfully", "user_id": str(user_id), "course_id": str(course_id)}

    async def complete_enrollment(
        self, registration_id: UUID,
        payload: AdminCompleteEnrollmentRequest, admin_id: UUID
    ) -> ManualRegistrationResponse:
        reg = await self.enroll_repo.get_manual_registration_by_id(registration_id)
        if not reg:
            raise NotFoundError("Registration", registration_id)
        if reg.status == "cancelled":
            raise ValidationError("Cannot complete a cancelled registration")

        reg = await self.enroll_repo.complete_registration(reg, notes=payload.notes)
        logger.info("admin_completed_registration", admin_id=str(admin_id), reg_id=str(registration_id))
        return _reg_response(reg)

    async def switch_to_manual(
        self, user_id: UUID, course_id: UUID,
        payload: AdminSwitchToManualRequest, admin_id: UUID
    ) -> ManualRegistrationResponse:
        """
        Convert a gateway-payment enrollment to manual registration.
        Keeps the Purchase intact (user keeps access) but adds manual registration record.
        """
        purchase = await self.enroll_repo.get_purchase(user_id, course_id)
        if not purchase:
            raise NotFoundError("Gateway purchase for this user/course")

        existing_reg = await self.enroll_repo.get_manual_registration(user_id, course_id)
        if existing_reg:
            raise ConflictError("A manual registration already exists for this user/course")

        reg = await self.enroll_repo.create_manual_registration(
            user_id=user_id,
            course_id=course_id,
            admin_id=admin_id,
            registration_type="manual",
            notes=f"[Switched from gateway] {payload.reason}\n{payload.notes or ''}".strip(),
        )
        reg = await self.enroll_repo.get_manual_registration_by_id(reg.id)
        logger.info("admin_switched_to_manual", admin_id=str(admin_id),
                    user_id=str(user_id), course_id=str(course_id))
        return _reg_response(reg)

    async def list_registrations(
        self, course_id=None, user_id=None, status=None, limit=50, offset=0
    ):
        return await self.enroll_repo.list_manual_registrations(
            course_id=course_id, user_id=user_id, status=status,
            limit=limit, offset=offset
        )


class AdminKeyService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.key_repo = AdminKeyRepository(db)
        self.enroll_repo = AdminEnrollmentRepository(db)
        self.user_repo = UserRepository(db)
        self.course_repo = CourseRepository(db)
        self.progress_repo = ProgressRepository(db)

    async def create_keys(
        self, payload: AdminCreateKeyRequest, admin_id: UUID
    ) -> list[RegistrationKeyResponse]:
        course = await self.course_repo.get_by_id(payload.course_id)
        if not course:
            raise NotFoundError("Course", payload.course_id)

        keys = await self.key_repo.create_keys(
            course_id=payload.course_id,
            created_by=admin_id,
            count=payload.count,
            batch_label=payload.batch_label,
            expires_at=payload.expires_at,
            notes=payload.notes,
        )
        logger.info("admin_keys_created", admin_id=str(admin_id),
                    count=len(keys), course_id=str(payload.course_id))
        return [_key_response(k) for k in keys]

    async def list_keys(self, course_id=None, batch_id=None, is_used=None, limit=100, offset=0):
        keys = await self.key_repo.list_keys(
            course_id=course_id, batch_id=batch_id,
            is_used=is_used, limit=limit, offset=offset
        )
        return [_key_response(k) for k in keys]

    async def redeem_key(
        self, payload: AdminRedeemKeyRequest, admin_id: UUID
    ) -> ManualRegistrationResponse:
        key = await self.key_repo.get_by_key(payload.key)
        if not key:
            raise NotFoundError("Registration key", payload.key)
        if key.is_used:
            raise ConflictError(f"Key '{payload.key}' has already been used")
        if key.expires_at and key.expires_at < _utcnow():
            raise ValidationError(f"Key '{payload.key}' has expired")

        user = await self.user_repo.get_by_id(payload.user_id)
        if not user:
            raise NotFoundError("User", payload.user_id)

        existing = await self.enroll_repo.get_purchase(payload.user_id, key.course_id)
        if existing:
            raise ConflictError("User is already enrolled in this course")

        # Grant access
        await self.enroll_repo.create_purchase(
            user_id=payload.user_id, course_id=key.course_id, amount_paid=0.0,
            currency=key.course.currency if key.course else "INR",
        )
        reg = await self.enroll_repo.create_manual_registration(
            user_id=payload.user_id, course_id=key.course_id,
            admin_id=admin_id, registration_type="key",
            notes=f"Redeemed key: {key.key} (batch: {key.batch_id})",
            key_used=key.key,
        )
        await self.key_repo.mark_used(key, used_by=payload.user_id)

        # Init progress
        total = await self.course_repo.count_total_lessons(key.course_id)
        existing_prog = await self.progress_repo.get_course_progress(payload.user_id, key.course_id)
        if not existing_prog:
            await self.progress_repo.init_course_progress(payload.user_id, key.course_id, total)

        reg = await self.enroll_repo.get_manual_registration_by_id(reg.id)
        logger.info("admin_key_redeemed", key=payload.key, user_id=str(payload.user_id))
        return _reg_response(reg)


class AdminProgressService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.progress_admin_repo = AdminProgressRepository(db)
        self.user_repo = UserRepository(db)
        self.course_repo = CourseRepository(db)

    async def update_lesson_progress(
        self, user_id: UUID, lesson_id: UUID, course_id: UUID,
        payload: AdminUpdateLessonProgressRequest, admin_id: UUID
    ) -> dict:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", user_id)

        await self.progress_admin_repo.upsert_lesson_progress(
            user_id=user_id, lesson_id=lesson_id, course_id=course_id,
            is_completed=payload.is_completed,
            watch_time_seconds=payload.watch_time_seconds,
        )
        # Recalculate aggregate
        prog = await self.progress_admin_repo.set_completed_lessons(
            user_id=user_id, course_id=course_id,
            completed_lesson_ids=[]  # recalculate from DB
        )
        # Re-run properly: count actual completed lessons
        from sqlalchemy import func, select
        from app.models.all_models import UserLessonProgress
        count_result = await self.db.execute(
            select(func.count(UserLessonProgress.id)).where(
                UserLessonProgress.user_id == user_id,
                UserLessonProgress.course_id == course_id,
                UserLessonProgress.is_completed == True,
            )
        )
        completed_count = count_result.scalar_one() or 0

        logger.info("admin_lesson_progress_updated", admin_id=str(admin_id),
                    user_id=str(user_id), lesson_id=str(lesson_id), completed=payload.is_completed)
        return {
            "message": "Lesson progress updated",
            "lesson_id": str(lesson_id),
            "is_completed": payload.is_completed,
            "course_completion_pct": float(prog.completion_pct),
        }

    async def override_course_progress(
        self, user_id: UUID, course_id: UUID,
        payload: AdminUpdateCourseProgressRequest, admin_id: UUID
    ) -> AdminProgressOverrideResponse:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", user_id)
        course = await self.course_repo.get_by_id(course_id)
        if not course:
            raise NotFoundError("Course", course_id)

        prog = await self.progress_admin_repo.set_completed_lessons(
            user_id=user_id,
            course_id=course_id,
            completed_lesson_ids=payload.completed_lesson_ids,
        )
        logger.info("admin_progress_overridden", admin_id=str(admin_id),
                    user_id=str(user_id), course_id=str(course_id),
                    completed=prog.completed_lessons)

        return AdminProgressOverrideResponse(
            user_id=user_id,
            course_id=course_id,
            completed_lessons=prog.completed_lessons,
            total_lessons=prog.total_lessons,
            completion_pct=float(prog.completion_pct),
            message=f"Progress updated: {prog.completed_lessons}/{prog.total_lessons} lessons complete",
        )

    async def get_dashboard_stats(self):
        return await self.progress_admin_repo.get_dashboard_stats()
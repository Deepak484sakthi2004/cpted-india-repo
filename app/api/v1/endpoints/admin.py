"""
app/api/v1/endpoints/admin.py
------------------------------
Admin-only API endpoints.
All routes require role=admin via require_role("admin") dependency.

Route groups:
  /admin/users          — user management
  /admin/enrollments    — manual enrollment + registration management
  /admin/keys           — registration key management
  /admin/progress       — lesson/course progress overrides
  /admin/dashboard      — stats
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_role
from app.db.session import get_db
from app.models.all_models import User
from app.schemas.admin_schemas import (
    AdminBulkEnrollRequest,
    AdminCancelEnrollmentRequest,
    AdminCompleteEnrollmentRequest,
    AdminCreateKeyRequest,
    AdminCreateUserRequest,
    AdminDashboardStats,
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
from app.services.admin_service import (
    AdminEnrollmentService,
    AdminKeyService,
    AdminProgressService,
    AdminUserService,
)

router = APIRouter(prefix="/admin", tags=["Admin"])
admin_required = require_role("admin")


# ===========================================================================
# Dashboard
# ===========================================================================

@router.get("/dashboard", response_model=AdminDashboardStats)
async def dashboard_stats(
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """Platform-wide statistics."""
    svc = AdminProgressService(db)
    return await svc.get_dashboard_stats()


# ===========================================================================
# User Management
# ===========================================================================

@router.get("/users")
async def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: Optional[str] = Query(default=None, description="Search by email or name"),
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """List all users. Supports search by email/name."""
    svc = AdminUserService(db)
    users = await svc.list_users(limit=limit, offset=offset, search=search)
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": u.is_active,
            "signup_allowed": u.signup_allowed,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.get("/users/{user_id}")
async def get_user(
    user_id: UUID,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """Get user details including all purchased courses."""
    svc = AdminUserService(db)
    user = await svc.get_user_detail(user_id)
    purchases = []
    for p in user.purchases:
        purchases.append({
            "course_id": p.course_id,
            "course_title": p.course.title,
            "course_slug": p.course.slug,
            "purchased_at": p.purchased_at,
            "amount_paid": float(p.amount_paid),
        })
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "signup_allowed": user.signup_allowed,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "purchases": purchases,
    }


@router.post("/users", status_code=201)
async def create_user(
    payload: AdminCreateUserRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a fully registered user directly.
    Bypasses the payment flow entirely.
    Use for: internal staff, beta testers, offline-paid students.
    """
    svc = AdminUserService(db)
    user = await svc.create_user(payload, admin_id=admin.id)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "message": "User created successfully. They can log in immediately.",
    }


@router.patch("/users/{user_id}")
async def update_user(
    user_id: UUID,
    payload: AdminUpdateUserRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """Update user fields: name, password, role, active status."""
    svc = AdminUserService(db)
    user = await svc.update_user(user_id, payload, admin_id=admin.id)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "message": "User updated successfully",
    }


# ===========================================================================
# Enrollment Management
# ===========================================================================

@router.get("/enrollments")
async def list_enrollments(
    course_id: Optional[UUID] = Query(default=None),
    user_id: Optional[UUID] = Query(default=None),
    status: Optional[str] = Query(default=None, pattern="^(active|cancelled|completed|pending)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """List manual registrations with optional filters."""
    svc = AdminEnrollmentService(db)
    regs = await svc.list_registrations(
        course_id=course_id, user_id=user_id,
        status=status, limit=limit, offset=offset
    )
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "user_email": r.user.email if r.user else "",
            "user_full_name": r.user.full_name if r.user else "",
            "course_id": r.course_id,
            "course_title": r.course.title if r.course else "",
            "registration_type": r.registration_type,
            "status": r.status,
            "notes": r.notes,
            "created_at": r.created_at,
            "cancelled_at": r.cancelled_at,
            "cancel_reason": r.cancel_reason,
        }
        for r in regs
    ]


@router.post("/enrollments", response_model=ManualRegistrationResponse, status_code=201)
async def enroll_user(
    payload: AdminEnrollUserRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Manually enroll a user in a course.
    Creates both a Purchase record (grants access) and a ManualRegistration record (audit trail).
    """
    svc = AdminEnrollmentService(db)
    return await svc.enroll_user(payload, admin_id=admin.id)


@router.post("/enrollments/bulk", status_code=201)
async def bulk_enroll(
    payload: AdminBulkEnrollRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Enroll multiple users in a single course at once.
    Returns count of enrolled + list of skipped with reasons.
    """
    svc = AdminEnrollmentService(db)
    return await svc.bulk_enroll(payload, admin_id=admin.id)


@router.delete("/enrollments/{user_id}/{course_id}")
async def cancel_enrollment(
    user_id: UUID,
    course_id: UUID,
    payload: AdminCancelEnrollmentRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Cancel a user's enrollment.
    Removes purchase access and marks the registration as cancelled.
    """
    svc = AdminEnrollmentService(db)
    return await svc.cancel_enrollment(user_id, course_id, payload, admin_id=admin.id)


@router.post("/enrollments/{registration_id}/complete", response_model=ManualRegistrationResponse)
async def complete_enrollment(
    registration_id: UUID,
    payload: AdminCompleteEnrollmentRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """Mark an ongoing enrollment as completed."""
    svc = AdminEnrollmentService(db)
    return await svc.complete_enrollment(registration_id, payload, admin_id=admin.id)


@router.post("/enrollments/{user_id}/{course_id}/switch-to-manual", response_model=ManualRegistrationResponse)
async def switch_to_manual(
    user_id: UUID,
    course_id: UUID,
    payload: AdminSwitchToManualRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Convert a gateway payment enrollment to manual registration.
    Use when: bank transfer payment, gateway issues, or offline payment.
    Keeps access intact — just adds a manual registration record for audit.
    """
    svc = AdminEnrollmentService(db)
    return await svc.switch_to_manual(user_id, course_id, payload, admin_id=admin.id)


# ===========================================================================
# Registration Keys
# ===========================================================================

@router.get("/keys", response_model=list[RegistrationKeyResponse])
async def list_keys(
    course_id: Optional[UUID] = Query(default=None),
    batch_id: Optional[str] = Query(default=None),
    is_used: Optional[bool] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """List registration keys with optional filters."""
    svc = AdminKeyService(db)
    return await svc.list_keys(
        course_id=course_id, batch_id=batch_id,
        is_used=is_used, limit=limit, offset=offset
    )


@router.post("/keys", response_model=list[RegistrationKeyResponse], status_code=201)
async def create_keys(
    payload: AdminCreateKeyRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate one or more registration keys for a course.
    Keys follow format: XXXX-XXXX-XXXX-XXXX
    Users or admins can redeem these to grant course access without payment.
    """
    svc = AdminKeyService(db)
    return await svc.create_keys(payload, admin_id=admin.id)


@router.post("/keys/redeem", response_model=ManualRegistrationResponse)
async def redeem_key(
    payload: AdminRedeemKeyRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Redeem a registration key on behalf of a user.
    Grants course access and marks the key as used.
    """
    svc = AdminKeyService(db)
    return await svc.redeem_key(payload, admin_id=admin.id)


# ===========================================================================
# Progress Management
# ===========================================================================

@router.patch("/progress/{user_id}/lessons/{lesson_id}")
async def update_lesson_progress(
    user_id: UUID,
    lesson_id: UUID,
    course_id: UUID = Query(..., description="Course ID the lesson belongs to"),
    payload: AdminUpdateLessonProgressRequest = ...,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Set a specific lesson as complete or incomplete for a user.
    Also recalculates the overall course completion percentage.
    """
    svc = AdminProgressService(db)
    return await svc.update_lesson_progress(user_id, lesson_id, course_id, payload, admin_id=admin.id)


@router.put("/progress/{user_id}/courses/{course_id}", response_model=AdminProgressOverrideResponse)
async def override_course_progress(
    user_id: UUID,
    course_id: UUID,
    payload: AdminUpdateCourseProgressRequest,
    admin: User = Depends(admin_required),
    db: AsyncSession = Depends(get_db),
):
    """
    Bulk-set course progress by providing the list of completed lesson IDs.
    All lessons NOT in the list will be marked incomplete.
    Useful for migrating students from another platform.
    """
    svc = AdminProgressService(db)
    return await svc.override_course_progress(user_id, course_id, payload, admin_id=admin.id)
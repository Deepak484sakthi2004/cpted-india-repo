"""
app/schemas/admin_schemas.py
-----------------------------
Request/response schemas for all admin endpoints.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.schemas.schemas import APIModel, CourseSummary, UserResponse


# ---------------------------------------------------------------------------
# User management
# ---------------------------------------------------------------------------

class AdminCreateUserRequest(APIModel):
    """Create a fully registered user directly — no payment required."""
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="student", pattern="^(student|admin)$")
    notes: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class AdminUpdateUserRequest(APIModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: Optional[str] = Field(default=None, pattern="^(student|admin)$")
    is_active: Optional[bool] = None


class AdminUserDetailResponse(APIModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    signup_allowed: bool
    created_at: datetime
    updated_at: datetime
    purchased_courses: list["AdminUserCourseItem"] = []


class AdminUserCourseItem(APIModel):
    course_id: UUID
    course_title: str
    course_slug: str
    registration_type: str   # gateway | manual | key
    status: str
    enrolled_at: datetime
    completion_pct: float


class AdminUserListItem(APIModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    course_count: int = 0


# ---------------------------------------------------------------------------
# Manual enrollment / registration
# ---------------------------------------------------------------------------

class AdminEnrollUserRequest(APIModel):
    """Enroll a user in a course manually — no payment gateway."""
    user_id: UUID
    course_id: UUID
    registration_type: str = Field(
        default="manual",
        pattern="^(manual|transferred|complimentary)$"
    )
    notes: Optional[str] = Field(default=None, max_length=500)


class AdminBulkEnrollRequest(APIModel):
    """Enroll multiple users in one course at once."""
    user_ids: list[UUID] = Field(min_length=1, max_length=100)
    course_id: UUID
    registration_type: str = Field(default="manual")
    notes: Optional[str] = None


class AdminCancelEnrollmentRequest(APIModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class AdminCompleteEnrollmentRequest(APIModel):
    """Force-mark a course as completed for a user."""
    notes: Optional[str] = None


class AdminSwitchToManualRequest(APIModel):
    """
    Convert a gateway payment enrollment to manual registration.
    Used when a payment was made outside the gateway (bank transfer, etc.)
    or when the gateway record needs to be superseded.
    """
    reason: str = Field(min_length=5, max_length=500)
    notes: Optional[str] = None


class ManualRegistrationResponse(APIModel):
    id: UUID
    user_id: UUID
    user_email: str
    user_full_name: str
    course_id: UUID
    course_title: str
    registration_type: str
    status: str
    notes: Optional[str]
    admin_id: Optional[UUID]
    created_at: datetime
    updated_at: datetime
    cancelled_at: Optional[datetime]
    cancel_reason: Optional[str]


# ---------------------------------------------------------------------------
# Registration keys
# ---------------------------------------------------------------------------

class AdminCreateKeyRequest(APIModel):
    course_id: UUID
    count: int = Field(default=1, ge=1, le=500)
    batch_label: Optional[str] = Field(default=None, max_length=100)
    expires_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class RegistrationKeyResponse(APIModel):
    id: UUID
    key: str
    course_id: UUID
    course_title: str
    batch_id: Optional[str]
    is_used: bool
    used_by: Optional[UUID]
    used_at: Optional[datetime]
    expires_at: Optional[datetime]
    notes: Optional[str]
    created_at: datetime


class AdminRedeemKeyRequest(APIModel):
    """Admin redeems a key on behalf of a user."""
    key: str
    user_id: UUID


# ---------------------------------------------------------------------------
# Progress management
# ---------------------------------------------------------------------------

class AdminUpdateLessonProgressRequest(APIModel):
    is_completed: bool
    watch_time_seconds: int = Field(default=0, ge=0)


class AdminUpdateCourseProgressRequest(APIModel):
    """
    Directly set completion percentage.
    Useful for migrating students from another platform.
    """
    completed_lesson_ids: list[UUID] = Field(
        default=[],
        description="List of lesson UUIDs to mark as completed. All others will be marked incomplete."
    )


class AdminProgressOverrideResponse(APIModel):
    user_id: UUID
    course_id: UUID
    completed_lessons: int
    total_lessons: int
    completion_pct: float
    message: str


# ---------------------------------------------------------------------------
# Dashboard / stats
# ---------------------------------------------------------------------------

class AdminDashboardStats(APIModel):
    total_users: int
    active_users: int
    total_courses: int
    published_courses: int
    total_enrollments: int
    manual_enrollments: int
    gateway_enrollments: int
    total_revenue: float
    pending_signups: int   # users with signup_allowed=True (paid, not registered)


class AdminEnrollmentListItem(APIModel):
    user_id: UUID
    user_email: str
    user_full_name: str
    course_id: UUID
    course_title: str
    source: str            # gateway | manual | key
    status: str
    enrolled_at: datetime
    completion_pct: float
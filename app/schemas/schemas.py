"""
app/schemas/
-----------
Pydantic v2 schemas for request validation and response serialization.
Separated from ORM models — never return raw ORM objects from endpoints.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Base config
# ---------------------------------------------------------------------------
class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------
class SignupRequest(APIModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class LoginRequest(APIModel):
    email: EmailStr
    password: str


class TokenResponse(APIModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshTokenRequest(APIModel):
    refresh_token: str


class UserResponse(APIModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Course schemas
# ---------------------------------------------------------------------------
class CourseSummary(APIModel):
    """Used in course listing. Light payload."""
    id: UUID
    title: str
    slug: str
    short_description: Optional[str]
    thumbnail_url: Optional[str]
    price: float
    currency: str
    instructor_name: Optional[str]
    total_duration_minutes: int


class LessonDetail(APIModel):
    id: UUID
    title: str
    description: Optional[str]
    lesson_type: str
    duration_minutes: int
    order: int
    is_preview: bool
    # content_url only returned if user purchased the course
    content_url: Optional[str] = None


class SectionDetail(APIModel):
    id: UUID
    title: str
    description: Optional[str]
    order: int
    lessons: list[LessonDetail]


class CourseDetail(APIModel):
    id: UUID
    title: str
    slug: str
    description: Optional[str]
    short_description: Optional[str]
    thumbnail_url: Optional[str]
    price: float
    currency: str
    instructor_name: Optional[str]
    total_duration_minutes: int
    sections: list[SectionDetail]


# ---------------------------------------------------------------------------
# Payment schemas
# ---------------------------------------------------------------------------
class CreatePaymentRequest(APIModel):
    course_id: UUID
    user_email: EmailStr
    user_full_name: str = Field(min_length=2, max_length=255)


class CreatePaymentResponse(APIModel):
    """Returned to frontend — contains everything needed to open payment modal."""
    internal_payment_id: UUID
    gateway_order_id: str
    amount: int           # In smallest currency unit
    currency: str
    gateway_key: str      # Public key to initialise SDK
    course_title: str


class WebhookPayload(APIModel):
    """Generic webhook fields — gateway adapters normalise to this."""
    gateway_payment_id: str
    gateway_order_id: str
    status: str           # success | failed
    signature: str
    raw: dict             # Full raw payload preserved for audit


# ---------------------------------------------------------------------------
# Progress schemas
# ---------------------------------------------------------------------------
class MarkLessonCompleteRequest(APIModel):
    lesson_id: UUID
    watch_time_seconds: int = Field(default=0, ge=0)


class LessonProgressItem(APIModel):
    lesson_id: UUID
    lesson_title: str
    is_completed: bool
    completed_at: Optional[datetime]


class SectionProgressItem(APIModel):
    section_id: UUID
    section_title: str
    lessons: list[LessonProgressItem]
    completed: int
    total: int


class CourseProgressResponse(APIModel):
    course_id: UUID
    course_title: str
    completion_pct: float
    completed_lessons: int
    total_lessons: int
    last_accessed_at: Optional[datetime]
    completed_at: Optional[datetime]
    sections: list[SectionProgressItem]


class PurchasedCourseItem(APIModel):
    course: CourseSummary
    purchased_at: datetime
    completion_pct: float
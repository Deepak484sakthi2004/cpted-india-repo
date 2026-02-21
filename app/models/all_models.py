"""
app/models/all_models.py
------------------------
All SQLAlchemy ORM models.

UUID vs INT reasoning:
- UUIDs used for entities exposed in URLs (users, courses, payments)
  to prevent enumeration attacks and simplify future merges/sharding.
- Serial INTs used only for high-volume junction tables (progress records)
  where performance matters more than opacity.

All models use:
- created_at / updated_at timestamps
- explicit table names (snake_case)
- indexed foreign keys
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


class User(Base):
    """
    Platform users. Created ONLY after a successful payment.
    signup_allowed flag prevents login before purchase confirmation.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(
        String(50), nullable=False, default="student"
    )  # student | admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    signup_allowed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )  # True only after confirmed payment

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    purchases: Mapped[list["Purchase"]] = relationship(
        back_populates="user", lazy="selectin"
    )
    course_progress: Mapped[list["UserCourseProgress"]] = relationship(
        back_populates="user"
    )

    def __repr__(self) -> str:
        return f"<User {self.email}>"


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------


class Course(Base):
    """
    A course offered on the platform.
    slug is URL-friendly unique identifier for public pages.
    """
    __tablename__ = "courses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    short_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    price: Mapped[float] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    instructor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    total_duration_minutes: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    sections: Mapped[list["CourseSection"]] = relationship(
        back_populates="course",
        order_by="CourseSection.order",
        cascade="all, delete-orphan",
    )
    purchases: Mapped[list["Purchase"]] = relationship(back_populates="course")

    def __repr__(self) -> str:
        return f"<Course {self.slug}>"


class CourseSection(Base):
    """
    A section (chapter/module) within a course.
    Ordered by 'order' column. Contains lessons.
    """
    __tablename__ = "course_sections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Relationships
    course: Mapped["Course"] = relationship(back_populates="sections")
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="section",
        order_by="Lesson.order",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("course_id", "order", name="uq_section_order"),
    )


class Lesson(Base):
    """
    Individual lesson within a section.
    lesson_type determines how the frontend renders it.
    """
    __tablename__ = "lessons"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("course_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    lesson_type: Mapped[str] = mapped_column(
        String(50), default="video", nullable=False
    )  # video | article | quiz
    content_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=0)
    order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_preview: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # Free preview before purchase

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Relationships
    section: Mapped["CourseSection"] = relationship(back_populates="lessons")

    __table_args__ = (
        UniqueConstraint("section_id", "order", name="uq_lesson_order"),
    )


# ---------------------------------------------------------------------------
# Purchases & Payments
# ---------------------------------------------------------------------------


class Purchase(Base):
    """
    Records a user's ownership of a course.
    Created after payment is confirmed.
    This is the authorization table checked on every course access.
    """
    __tablename__ = "purchases"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amount_paid: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="purchases")
    course: Mapped["Course"] = relationship(back_populates="purchases")

    __table_args__ = (
        # A user can only purchase a course once
        UniqueConstraint("user_id", "course_id", name="uq_user_course_purchase"),
    )


class Payment(Base):
    """
    Raw payment transaction record.
    Decoupled from Purchase — a failed payment has no Purchase.
    Idempotency enforced via gateway_payment_id unique constraint.

    Status flow: pending → success | failed | refunded
    """
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Who is paying (may be NULL if user not created yet — pre-signup flow)
    user_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Gateway-specific fields
    gateway: Mapped[str] = mapped_column(String(50), nullable=False)  # razorpay|stripe
    gateway_order_id: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    gateway_payment_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )  # Unique — idempotency key for webhooks

    # Amounts in smallest currency unit (paise for INR, cents for USD)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="pending", index=True
    )  # pending | success | failed | refunded

    # Raw webhook payload for audit
    raw_webhook: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'success', 'failed', 'refunded')",
            name="chk_payment_status",
        ),
    )


# ---------------------------------------------------------------------------
# Progress Tracking
# ---------------------------------------------------------------------------


class UserCourseProgress(Base):
    """
    Aggregate progress for a user on a course.
    Maintained as a denormalized summary to avoid recounting lessons on
    every progress query. Updated via DB trigger or service layer.

    completion_pct = completed_lessons / total_lessons * 100
    """
    __tablename__ = "user_course_progress"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    total_lessons: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_lessons: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_pct: Mapped[float] = mapped_column(
        Numeric(5, 2), default=0.00, nullable=False
    )
    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="course_progress")
    course: Mapped["Course"] = relationship()

    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course_progress"),
    )


class UserLessonProgress(Base):
    """
    Tracks which lessons a user has completed.
    Granular record — one row per user/lesson.
    Use INT PK here since this table will be very large.
    """
    __tablename__ = "user_lesson_progress"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    watch_time_seconds: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson_progress"),
    )

# ---------------------------------------------------------------------------
# Manual Registration (Admin-created enrollments — no payment gateway)
# ---------------------------------------------------------------------------


class ManualRegistration(Base):
    """
    Tracks admin-created course enrollments.
    Separate from Payment so audit trail is clean.

    registration_type:
      - manual     : admin enrolled user directly (no payment)
      - key        : user redeemed a registration key
      - transferred: moved from another user
      - complimentary: free access granted by admin

    status:
      - active    : user has access
      - cancelled : access revoked by admin
      - completed : course finished
      - pending   : created but not yet activated
    """
    __tablename__ = "manual_registrations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    registration_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="manual"
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="active", index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )  # which admin performed the action
    registration_key_used: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    cancel_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    course: Mapped["Course"] = relationship()
    admin: Mapped["User | None"] = relationship(foreign_keys=[admin_id])

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'cancelled', 'completed', 'pending')",
            name="chk_manual_reg_status",
        ),
        CheckConstraint(
            "registration_type IN ('manual', 'key', 'transferred', 'complimentary')",
            name="chk_manual_reg_type",
        ),
    )


class RegistrationKey(Base):
    """
    Pre-generated access keys an admin creates.
    User redeems key → gets course access without payment gateway.

    One key = one use (is_used flips to True on redemption).
    Batch keys can share a batch_id for bulk management.
    """
    __tablename__ = "registration_keys"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    key: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    batch_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )  # group keys for bulk operations
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    used_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    # Relationships
    course: Mapped["Course"] = relationship()

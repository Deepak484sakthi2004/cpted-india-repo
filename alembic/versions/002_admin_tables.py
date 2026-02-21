"""Add admin tables: manual_registrations and registration_keys

Revision ID: 002_admin_tables
Revises: 001_initial_schema
Create Date: 2024-01-02 00:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_admin_tables"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ----------------------------------------------------------------
    # manual_registrations
    # ----------------------------------------------------------------
    op.create_table(
        "manual_registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("course_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registration_type", sa.String(50), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(50), nullable=False, server_default="active"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("admin_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("registration_key_used", sa.String(255), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cancel_reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('active', 'cancelled', 'completed', 'pending')",
            name="chk_manual_reg_status",
        ),
        sa.CheckConstraint(
            "registration_type IN ('manual', 'key', 'transferred', 'complimentary')",
            name="chk_manual_reg_type",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_manual_reg_user_id", "manual_registrations", ["user_id"])
    op.create_index("ix_manual_reg_course_id", "manual_registrations", ["course_id"])
    op.create_index("ix_manual_reg_status", "manual_registrations", ["status"])

    # updated_at trigger
    op.execute("""
        CREATE TRIGGER trigger_update_manual_registrations_updated_at
        BEFORE UPDATE ON manual_registrations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ----------------------------------------------------------------
    # registration_keys
    # ----------------------------------------------------------------
    op.create_table(
        "registration_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("course_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("batch_id", sa.String(100), nullable=True),
        sa.Column("is_used", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("used_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_index("ix_reg_keys_key", "registration_keys", ["key"])
    op.create_index("ix_reg_keys_course_id", "registration_keys", ["course_id"])
    op.create_index("ix_reg_keys_batch_id", "registration_keys", ["batch_id"])


def downgrade() -> None:
    op.drop_table("registration_keys")
    op.execute("DROP TRIGGER IF EXISTS trigger_update_manual_registrations_updated_at ON manual_registrations")
    op.drop_table("manual_registrations")
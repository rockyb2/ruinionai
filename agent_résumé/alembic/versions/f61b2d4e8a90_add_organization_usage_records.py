"""Ajoute le comptage d'usage par organisation et par réunion.

Revision ID: f61b2d4e8a90
Revises: e84a6c1b2d90
"""

from alembic import op
import sqlalchemy as sa


revision = "f61b2d4e8a90"
down_revision = "e84a6c1b2d90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organization_usage_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "meeting_id",
            sa.Integer(),
            sa.ForeignKey("meetings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("operation_key", sa.String(length=64), nullable=False),
        sa.Column(
            "source",
            sa.String(length=24),
            server_default="meeting",
            nullable=False,
        ),
        sa.Column("measured_seconds", sa.Integer(), nullable=False),
        sa.Column("billable_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default="recorded",
            nullable=False,
        ),
        sa.Column(
            "metering_version",
            sa.Integer(),
            server_default="1",
            nullable=False,
        ),
        sa.Column("measured_at", sa.DateTime(), nullable=False),
        sa.Column("voided_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "measured_seconds > 0",
            name="ck_organization_usage_records_measured_positive",
        ),
        sa.CheckConstraint(
            "billable_seconds >= 0",
            name="ck_organization_usage_records_billable_nonnegative",
        ),
        sa.CheckConstraint(
            "status IN ('recorded', 'voided')",
            name="ck_organization_usage_records_status",
        ),
        sa.CheckConstraint(
            "(status = 'recorded' AND voided_at IS NULL) OR "
            "(status = 'voided' AND voided_at IS NOT NULL)",
            name="ck_organization_usage_records_voided_at",
        ),
        sa.UniqueConstraint(
            "meeting_id",
            name="uq_organization_usage_records_meeting",
        ),
    )
    op.create_index(
        "ix_organization_usage_records_organization_id",
        "organization_usage_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_organization_usage_records_meeting_id",
        "organization_usage_records",
        ["meeting_id"],
    )
    op.create_index(
        "ix_organization_usage_records_operation_key",
        "organization_usage_records",
        ["operation_key"],
        unique=True,
    )
    op.create_index(
        "ix_organization_usage_records_status",
        "organization_usage_records",
        ["status"],
    )
    op.create_index(
        "ix_organization_usage_records_measured_at",
        "organization_usage_records",
        ["measured_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_organization_usage_records_measured_at",
        table_name="organization_usage_records",
    )
    op.drop_index(
        "ix_organization_usage_records_status",
        table_name="organization_usage_records",
    )
    op.drop_index(
        "ix_organization_usage_records_operation_key",
        table_name="organization_usage_records",
    )
    op.drop_index(
        "ix_organization_usage_records_meeting_id",
        table_name="organization_usage_records",
    )
    op.drop_index(
        "ix_organization_usage_records_organization_id",
        table_name="organization_usage_records",
    )
    op.drop_table("organization_usage_records")

"""Add the provider-side payment identifier.

Revision ID: h83d4f6a0c12
Revises: g72c3e5f9b01
"""

from alembic import op
import sqlalchemy as sa


revision = "h83d4f6a0c12"
down_revision = "g72c3e5f9b01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "payments",
        sa.Column("provider_payment_id", sa.String(length=150), nullable=True),
    )
    op.create_index(
        "ix_payments_provider_payment_id",
        "payments",
        ["provider_payment_id"],
        unique=True,
    )


def downgrade():
    op.drop_index("ix_payments_provider_payment_id", table_name="payments")
    op.drop_column("payments", "provider_payment_id")

"""Ajoute abonnements, paiements et crédits de transcription.

Revision ID: g72c3e5f9b01
Revises: f61b2d4e8a90
"""

from datetime import datetime
from uuid import uuid4

from alembic import context, op
import sqlalchemy as sa


revision = "g72c3e5f9b01"
down_revision = "f61b2d4e8a90"
branch_labels = None
depends_on = None

FREE_PLAN_ID = "00000000-0000-4000-8000-000000000001"
ESSENTIAL_PLAN_ID = "00000000-0000-4000-8000-000000000002"


def upgrade() -> None:
    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(30), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("price_xof", sa.Integer(), nullable=False),
        sa.Column("included_minutes", sa.Integer(), nullable=False),
        sa.Column("max_members", sa.Integer(), nullable=False),
        sa.Column("billing_interval", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("price_xof >= 0", name="ck_subscription_plans_price_nonnegative"),
        sa.CheckConstraint("included_minutes > 0", name="ck_subscription_plans_minutes_positive"),
        sa.CheckConstraint("max_members > 0", name="ck_subscription_plans_members_positive"),
        sa.CheckConstraint("billing_interval IN ('once', 'monthly')", name="ck_subscription_plans_interval"),
    )
    op.create_index("ix_subscription_plans_code", "subscription_plans", ["code"], unique=True)

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", sa.String(36), sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=True),
        sa.Column("auto_renew", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('active', 'expired', 'canceled')", name="ck_subscriptions_status"),
    )
    op.create_index("ix_subscriptions_organization_id", "subscriptions", ["organization_id"])
    op.create_index("ix_subscriptions_plan_id", "subscriptions", ["plan_id"])
    op.create_index("ix_subscriptions_status", "subscriptions", ["status"])
    op.create_index("ix_subscriptions_ends_at", "subscriptions", ["ends_at"])
    op.create_index("uq_subscriptions_one_active_per_org", "subscriptions", ["organization_id"], unique=True, postgresql_where=sa.text("status = 'active'"))

    op.create_table(
        "payments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subscription_id", sa.String(36), sa.ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("provider_reference", sa.String(150), nullable=False),
        sa.Column("amount_xof", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), server_default="XOF", nullable=False),
        sa.Column("payment_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("amount_xof >= 0", name="ck_payments_amount_nonnegative"),
        sa.CheckConstraint("payment_type IN ('subscription', 'topup')", name="ck_payments_type"),
        sa.CheckConstraint("status IN ('pending', 'success', 'failed', 'refunded')", name="ck_payments_status"),
    )
    for name, columns, unique in (
        ("ix_payments_organization_id", ["organization_id"], False),
        ("ix_payments_subscription_id", ["subscription_id"], False),
        ("ix_payments_provider_reference", ["provider_reference"], True),
        ("ix_payments_status", ["status"], False),
    ):
        op.create_index(name, "payments", columns, unique=unique)

    op.create_table(
        "credit_grants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subscription_id", sa.String(36), sa.ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("payment_id", sa.String(36), sa.ForeignKey("payments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("total_seconds", sa.Integer(), nullable=False),
        sa.Column("consumed_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reserved_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("source IN ('trial', 'subscription', 'topup', 'adjustment')", name="ck_credit_grants_source"),
        sa.CheckConstraint("total_seconds > 0", name="ck_credit_grants_total_positive"),
        sa.CheckConstraint("consumed_seconds >= 0", name="ck_credit_grants_consumed_nonnegative"),
        sa.CheckConstraint("reserved_seconds >= 0", name="ck_credit_grants_reserved_nonnegative"),
        sa.CheckConstraint("consumed_seconds + reserved_seconds <= total_seconds", name="ck_credit_grants_within_total"),
    )
    for name, columns in (
        ("ix_credit_grants_organization_id", ["organization_id"]),
        ("ix_credit_grants_subscription_id", ["subscription_id"]),
        ("ix_credit_grants_payment_id", ["payment_id"]),
        ("ix_credit_grants_expires_at", ["expires_at"]),
    ):
        op.create_index(name, "credit_grants", columns)

    op.create_table(
        "credit_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("credit_grant_id", sa.String(36), sa.ForeignKey("credit_grants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("meeting_id", sa.Integer(), sa.ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("operation_id", sa.String(64), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("seconds", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("type IN ('reserve', 'consume', 'release')", name="ck_credit_transactions_type"),
        sa.CheckConstraint("seconds > 0", name="ck_credit_transactions_seconds_positive"),
        sa.UniqueConstraint("operation_id", "credit_grant_id", "type", name="uq_credit_transactions_operation_grant_type"),
    )
    for name, columns in (
        ("ix_credit_transactions_credit_grant_id", ["credit_grant_id"]),
        ("ix_credit_transactions_meeting_id", ["meeting_id"]),
        ("ix_credit_transactions_operation_id", ["operation_id"]),
        ("ix_credit_transactions_type", ["type"]),
    ):
        op.create_index(name, "credit_transactions", columns)

    now = datetime.utcnow()
    plans = sa.table(
        "subscription_plans",
        sa.column("id", sa.String(36)),
        sa.column("code", sa.String(30)),
        sa.column("name", sa.String(100)),
        sa.column("price_xof", sa.Integer()),
        sa.column("included_minutes", sa.Integer()),
        sa.column("max_members", sa.Integer()),
        sa.column("billing_interval", sa.String(20)),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime()),
    )
    op.bulk_insert(plans, [
        {"id": FREE_PLAN_ID, "code": "FREE", "name": "Découverte", "price_xof": 0, "included_minutes": 40, "max_members": 1, "billing_interval": "once", "is_active": True, "created_at": now},
        {"id": ESSENTIAL_PLAN_ID, "code": "ESSENTIAL", "name": "Essentiel", "price_xof": 5000, "included_minutes": 600, "max_members": 10, "billing_interval": "monthly", "is_active": True, "created_at": now},
    ])

    if context.is_offline_mode():
        return

    bind = op.get_bind()
    subscriptions = sa.table("subscriptions", sa.column("id"), sa.column("organization_id"), sa.column("plan_id"), sa.column("status"), sa.column("starts_at"), sa.column("ends_at"), sa.column("auto_renew"), sa.column("created_at"))
    grants = sa.table("credit_grants", sa.column("id"), sa.column("organization_id"), sa.column("subscription_id"), sa.column("payment_id"), sa.column("source"), sa.column("total_seconds"), sa.column("consumed_seconds"), sa.column("reserved_seconds"), sa.column("expires_at"), sa.column("created_at"))
    organization_ids = [row[0] for row in bind.execute(sa.text("SELECT id FROM organizations"))]
    for organization_id in organization_ids:
        subscription_id = str(uuid4())
        bind.execute(subscriptions.insert().values(id=subscription_id, organization_id=organization_id, plan_id=FREE_PLAN_ID, status="active", starts_at=now, ends_at=None, auto_renew=False, created_at=now))
        bind.execute(grants.insert().values(id=str(uuid4()), organization_id=organization_id, subscription_id=subscription_id, payment_id=None, source="trial", total_seconds=2400, consumed_seconds=0, reserved_seconds=0, expires_at=None, created_at=now))


def downgrade() -> None:
    op.drop_table("credit_transactions")
    op.drop_table("credit_grants")
    op.drop_table("payments")
    op.drop_index("uq_subscriptions_one_active_per_org", table_name="subscriptions")
    op.drop_table("subscriptions")
    op.drop_table("subscription_plans")

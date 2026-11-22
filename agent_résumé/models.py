from database import Base
from sqlalchemy import Column, Integer, String, Text, DateTime,ForeignKey,Boolean,Enum
from sqlalchemy import CheckConstraint, UniqueConstraint, JSON, Float, Index, text
from sqlalchemy.orm import relationship
from datetime import datetime
from uuid import uuid4





# organisation Saas

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String, index=True)
    last_name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    is_active = Column(Boolean, default=True)
    is_super_admin = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    failed_login_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(DateTime, nullable=True)
    accepted_terms_at = Column(DateTime, nullable=True)
    accepted_terms_version = Column(String(20), nullable=True)
    email_verified_at = Column(DateTime, nullable=True, index=True)
    onboarding_version = Column(Integer, nullable=False, default=1, server_default="1")
    onboarding_steps = Column(JSON, nullable=False, default=dict, server_default="{}")
    onboarding_completed_at = Column(DateTime, nullable=True)
    onboarding_dismissed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    memberships = relationship(
        "OrganizationMember",
        back_populates="user",
    )
    meetings = relationship(
        "Meeting",
        back_populates="created_by",
    )
    sent_invitations = relationship(
        "OrganizationInvitation",
        back_populates="invited_by",
    )
    notifications = relationship(
        "OrganizationNotification",
        back_populates="user",
        passive_deletes=True,
    )
    email_verification_tokens = relationship(
        "EmailVerificationToken",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    password_reset_codes = relationship(
        "PasswordResetCode",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Seule l'empreinte SHA-256 du jeton envoye par e-mail est conservee.
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship(
        "User",
        back_populates="email_verification_tokens",
    )


class PasswordResetCode(Base):
    __tablename__ = "password_reset_codes"

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Le code en clair n'est jamais conservé en base.
    code_hash = Column(String(64), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False, index=True)
    used_at = Column(DateTime, nullable=True)
    failed_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship(
        "User",
        back_populates="password_reset_codes",
    )


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    description = Column(Text, nullable=True)
    invitation_expiration_days = Column(
        Integer,
        nullable=False,
        default=7,
        server_default="7",
    )
    allow_admin_invitations = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    invitation_notifications_enabled = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    __table_args__ = (
        CheckConstraint(
            "invitation_expiration_days BETWEEN 1 AND 30",
            name="ck_organizations_invitation_expiration_days",
        ),
    )

    members = relationship("OrganizationMember", back_populates="organization")
    meetings = relationship("Meeting", back_populates="organization")
    invitations = relationship("OrganizationInvitation", back_populates="organization")
    notifications = relationship(
        "OrganizationNotification",
        back_populates="organization",
        passive_deletes=True,
    )
    usage_records = relationship(
        "OrganizationUsageRecord",
        back_populates="organization",
        passive_deletes=True,
    )
    subscriptions = relationship("Subscription", back_populates="organization")
    payments = relationship("Payment", back_populates="organization")
    credit_grants = relationship("CreditGrant", back_populates="organization")


class OrganizationMember(Base):
    __tablename__ = "organization_members"

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "user_id",
            name="uq_organization_members_organization_user",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    role = Column(
        Enum(
            "owner",
            "admin",
            "member",
            name="organization_member_role",
        ),
        nullable=False,
        default="member",
        server_default="member",
    )
    status = Column(
        Enum(
            "active",
            "inactive",
            name="organization_member_status",
        ),
        nullable=False,
        default="active",
        server_default="active",
    )
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    organization = relationship("Organization", back_populates="members")
    user = relationship("User", back_populates="memberships")


class OrganizationInvitation(Base):
    __tablename__ = "organization_invitations"

    id = Column(Integer, primary_key=True, index=True)

    organization_id = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    email = Column(
        String(255),
        nullable=False,
        index=True,
    )

    role = Column(
        Enum(
            "admin",
            "member",
            name="organization_invitation_role",
        ),
        nullable=False,
        default="member",
        server_default="member",
    )

    # Empreinte SHA-256 du jeton aléatoire envoyé dans l'invitation.
    token_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    invited_by_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    status = Column(
        Enum(
            "pending",
            "accepted",
            "declined",
            "revoked",
            name="organization_invitation_status",
        ),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    created_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
    )

    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Date limite obligatoire, calculée lors de la création.
    # Les dates suivent la convention UTC du projet.
    expires_at = Column(DateTime, nullable=False)

    accepted_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)

    organization = relationship(
        "Organization",
        back_populates="invitations",
    )

    invited_by = relationship(
        "User",
        back_populates="sent_invitations",
    )

    notifications = relationship(
        "OrganizationNotification",
        back_populates="invitation",
        passive_deletes=True,
    )


class OrganizationNotification(Base):
    __tablename__ = "organization_notifications"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "kind",
            "invitation_id",
            name="uq_organization_notifications_user_kind_invitation",
        ),
        UniqueConstraint(
            "user_id", "kind", "meeting_id",
            name="uq_organization_notifications_user_kind_meeting",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    invitation_id = Column(
        Integer,
        ForeignKey("organization_invitations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    kind = Column(String(40), nullable=False)
    meeting_id = Column(
        Integer, ForeignKey("meetings.id", ondelete="CASCADE"), nullable=True, index=True,
    )
    title = Column(String(180), nullable=False)
    message = Column(String(500), nullable=False)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="notifications")
    user = relationship("User", back_populates="notifications")
    invitation = relationship(
        "OrganizationInvitation",
        back_populates="notifications",
    )


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String, index=True)
    transcription = Column(Text)
    date = Column(DateTime, default=datetime.utcnow)
    participants = Column(Text, nullable=True)
    summary_short = Column(Text, nullable=True)
    summary_long = Column(Text, nullable=True)
    report_path = Column(String, nullable=True)
    audio_manifest = Column(JSON, nullable=True)
    audio_path = Column(String, nullable=True)
    audio_duration = Column(Float, nullable=True)
    transcription_segments = Column(JSON, nullable=True)
    processing_status = Column(String(24), nullable=False, default="idle", server_default="idle", index=True)
    processing_error = Column(Text, nullable=True)
    processing_token = Column(String(36), nullable=True)
    processing_expires_at = Column(DateTime, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    organization = relationship("Organization", back_populates="meetings")
    created_by = relationship("User", back_populates="meetings")
    invited_members = relationship(
        "MeetingParticipant", cascade="all, delete-orphan", lazy="selectin",
        order_by="MeetingParticipant.id", passive_deletes=True,
    )
    usage_record = relationship(
        "OrganizationUsageRecord",
        back_populates="meeting",
        uselist=False,
        passive_deletes=True,
    )
    credit_transactions = relationship(
        "CreditTransaction",
        back_populates="meeting",
        passive_deletes=True,
    )

    @property
    def audio_available(self):
        return bool(self.audio_path)

    @property
    def has_source_audio(self):
        return bool(self.audio_manifest or self.audio_path)

    @property
    def participant_member_ids(self):
        return [participant.member_id for participant in self.invited_members]

    @property
    def summary(self):
        return self.summary_long

    @summary.setter
    def summary(self, value):
        self.summary_long = value


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"
    __table_args__ = (
        UniqueConstraint("meeting_id", "member_id", name="uq_meeting_participants_meeting_member"),
    )

    id = Column(Integer, primary_key=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    member_id = Column(Integer, ForeignKey("organization_members.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class OrganizationUsageRecord(Base):
    """Relevé idempotent de l'usage produit par une réunion.

    La mesure est conservée indépendamment de tout abonnement ou prestataire de
    paiement. Une réunion ne peut produire qu'un relevé actif dans cette
    première version du compteur.
    """

    __tablename__ = "organization_usage_records"
    __table_args__ = (
        UniqueConstraint(
            "meeting_id",
            name="uq_organization_usage_records_meeting",
        ),
        CheckConstraint(
            "measured_seconds > 0",
            name="ck_organization_usage_records_measured_positive",
        ),
        CheckConstraint(
            "billable_seconds >= 0",
            name="ck_organization_usage_records_billable_nonnegative",
        ),
        CheckConstraint(
            "status IN ('recorded', 'voided')",
            name="ck_organization_usage_records_status",
        ),
        CheckConstraint(
            "(status = 'recorded' AND voided_at IS NULL) OR "
            "(status = 'voided' AND voided_at IS NOT NULL)",
            name="ck_organization_usage_records_voided_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    organization_id = Column(
        Integer,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    meeting_id = Column(
        Integer,
        ForeignKey("meetings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    operation_key = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
        default=lambda: str(uuid4()),
    )
    source = Column(
        String(24),
        nullable=False,
        default="meeting",
        server_default="meeting",
    )
    measured_seconds = Column(Integer, nullable=False)
    billable_seconds = Column(Integer, nullable=False)
    status = Column(
        String(16),
        nullable=False,
        default="recorded",
        server_default="recorded",
        index=True,
    )
    metering_version = Column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )
    measured_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        index=True,
    )
    voided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    organization = relationship("Organization", back_populates="usage_records")
    meeting = relationship("Meeting", back_populates="usage_record")


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    __table_args__ = (
        CheckConstraint("price_xof >= 0", name="ck_subscription_plans_price_nonnegative"),
        CheckConstraint("included_minutes > 0", name="ck_subscription_plans_minutes_positive"),
        CheckConstraint("max_members > 0", name="ck_subscription_plans_members_positive"),
        CheckConstraint("billing_interval IN ('once', 'monthly')", name="ck_subscription_plans_interval"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code = Column(String(30), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    price_xof = Column(Integer, nullable=False)
    included_minutes = Column(Integer, nullable=False)
    max_members = Column(Integer, nullable=False)
    billing_interval = Column(String(20), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    subscriptions = relationship("Subscription", back_populates="plan")


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'expired', 'canceled')", name="ck_subscriptions_status"),
        Index(
            "uq_subscriptions_one_active_per_org",
            "organization_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(String(36), ForeignKey("subscription_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="active", server_default="active", index=True)
    starts_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    ends_at = Column(DateTime, nullable=True, index=True)
    auto_renew = Column(Boolean, nullable=False, default=False, server_default="false")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="subscriptions")
    plan = relationship("SubscriptionPlan", back_populates="subscriptions")
    payments = relationship("Payment", back_populates="subscription")
    credit_grants = relationship("CreditGrant", back_populates="subscription")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_xof >= 0", name="ck_payments_amount_nonnegative"),
        CheckConstraint("payment_type IN ('subscription', 'topup')", name="ck_payments_type"),
        CheckConstraint("status IN ('pending', 'success', 'failed', 'refunded')", name="ck_payments_status"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id = Column(String(36), ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True, index=True)
    provider = Column(String(30), nullable=False)
    provider_reference = Column(String(150), nullable=False, unique=True, index=True)
    provider_payment_id = Column(String(150), nullable=True, unique=True, index=True)
    amount_xof = Column(Integer, nullable=False)
    currency = Column(String(3), nullable=False, default="XOF", server_default="XOF")
    payment_type = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="pending", server_default="pending", index=True)
    paid_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="payments")
    subscription = relationship("Subscription", back_populates="payments")
    credit_grants = relationship("CreditGrant", back_populates="payment")


class CreditGrant(Base):
    __tablename__ = "credit_grants"
    __table_args__ = (
        CheckConstraint("source IN ('trial', 'subscription', 'topup', 'adjustment')", name="ck_credit_grants_source"),
        CheckConstraint("total_seconds > 0", name="ck_credit_grants_total_positive"),
        CheckConstraint("consumed_seconds >= 0", name="ck_credit_grants_consumed_nonnegative"),
        CheckConstraint("reserved_seconds >= 0", name="ck_credit_grants_reserved_nonnegative"),
        CheckConstraint("consumed_seconds + reserved_seconds <= total_seconds", name="ck_credit_grants_within_total"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id = Column(String(36), ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True, index=True)
    payment_id = Column(String(36), ForeignKey("payments.id", ondelete="SET NULL"), nullable=True, index=True)
    source = Column(String(20), nullable=False)
    total_seconds = Column(Integer, nullable=False)
    consumed_seconds = Column(Integer, nullable=False, default=0, server_default="0")
    reserved_seconds = Column(Integer, nullable=False, default=0, server_default="0")
    expires_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="credit_grants")
    subscription = relationship("Subscription", back_populates="credit_grants")
    payment = relationship("Payment", back_populates="credit_grants")
    transactions = relationship("CreditTransaction", back_populates="credit_grant")


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"
    __table_args__ = (
        CheckConstraint("type IN ('reserve', 'consume', 'release')", name="ck_credit_transactions_type"),
        CheckConstraint("seconds > 0", name="ck_credit_transactions_seconds_positive"),
        UniqueConstraint("operation_id", "credit_grant_id", "type", name="uq_credit_transactions_operation_grant_type"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    credit_grant_id = Column(String(36), ForeignKey("credit_grants.id", ondelete="CASCADE"), nullable=False, index=True)
    meeting_id = Column(Integer, ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True)
    operation_id = Column(String(64), nullable=False, index=True)
    type = Column(String(20), nullable=False, index=True)
    seconds = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    credit_grant = relationship("CreditGrant", back_populates="transactions")
    meeting = relationship("Meeting", back_populates="credit_transactions")


class AuditLog(Base):
    """Journal append-only des actions de sécurité et d'administration."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    actor_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = Column(String(80), nullable=False, index=True)
    target_type = Column(String(80), nullable=True, index=True)
    target_id = Column(String(120), nullable=True)
    method = Column(String(10), nullable=True)
    path = Column(String(500), nullable=True)
    status_code = Column(Integer, nullable=True)
    ip_hash = Column(String(64), nullable=True, index=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)

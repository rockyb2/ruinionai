"""Règles métier des abonnements et crédits, indépendantes du prestataire."""

import math
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from billing.exceptions import InsufficientCredits, MemberLimitReached
from models import (
    CreditGrant,
    CreditTransaction,
    Meeting,
    OrganizationMember,
    OrganizationUsageRecord,
    Payment,
    Subscription,
    SubscriptionPlan,
)

FREE_CODE = "FREE"
ESSENTIAL_CODE = "ESSENTIAL"
TRIAL_SECONDS = 40 * 60
TOPUP_SECONDS = 5 * 60 * 60
TOPUP_PRICE_XOF = 2500


def active_subscription(db: Session, organization_id: int, *, lock: bool = False) -> Subscription:
    query = db.query(Subscription).filter(
        Subscription.organization_id == organization_id,
        Subscription.status == "active",
    )
    if lock:
        query = query.with_for_update()
    else:
        query = query.options(joinedload(Subscription.plan))
    subscription = query.first()
    if subscription is None:
        raise RuntimeError("Aucun abonnement actif pour cette organisation.")
    if subscription.ends_at and subscription.ends_at <= datetime.utcnow():
        subscription.status = "expired"
        raise InsufficientCredits("L’abonnement de votre organisation a expiré.")
    return subscription


def provision_trial(db: Session, organization_id: int) -> Subscription:
    existing = db.query(Subscription).filter(Subscription.organization_id == organization_id).first()
    if existing:
        return existing
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.code == FREE_CODE).first()
    if plan is None:
        plan = SubscriptionPlan(
            code=FREE_CODE,
            name="Découverte",
            price_xof=0,
            included_minutes=40,
            max_members=1,
            billing_interval="once",
            is_active=True,
        )
        db.add(plan)
        db.flush()
    subscription = Subscription(
        organization_id=organization_id,
        plan_id=plan.id,
        status="active",
        starts_at=datetime.utcnow(),
        auto_renew=False,
    )
    db.add(subscription)
    db.flush()
    db.add(CreditGrant(
        organization_id=organization_id,
        subscription_id=subscription.id,
        source="trial",
        total_seconds=plan.included_minutes * 60,
    ))
    return subscription


def ensure_member_capacity(db: Session, organization_id: int) -> None:
    subscription = db.query(Subscription).filter(
        Subscription.organization_id == organization_id,
        Subscription.status == "active",
    ).with_for_update().first()
    # Les bases créées avant la migration restent utilisables pendant le
    # déploiement. La migration provisionne ensuite toutes les organisations.
    if subscription is None:
        return
    plan = db.get(SubscriptionPlan, subscription.plan_id)
    members = db.query(func.count(OrganizationMember.id)).filter(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.status == "active",
    ).scalar() or 0
    if members >= plan.max_members:
        raise MemberLimitReached(
            f"L’offre {plan.name} autorise {plan.max_members} membre(s)."
        )


def usable_grants(db: Session, organization_id: int, *, lock: bool = False):
    now = datetime.utcnow()
    query = db.query(CreditGrant).filter(
        CreditGrant.organization_id == organization_id,
        (CreditGrant.expires_at.is_(None) | (CreditGrant.expires_at > now)),
        CreditGrant.consumed_seconds + CreditGrant.reserved_seconds < CreditGrant.total_seconds,
    ).order_by(CreditGrant.expires_at.asc().nullslast(), CreditGrant.created_at, CreditGrant.id)
    if lock:
        query = query.with_for_update()
    return query.all()


def usage_snapshot(db: Session, organization_id: int) -> dict:
    subscription = active_subscription(db, organization_id)
    now = datetime.utcnow()
    grants = db.query(CreditGrant).filter(
        CreditGrant.organization_id == organization_id,
        (CreditGrant.expires_at.is_(None) | (CreditGrant.expires_at > now)),
    ).order_by(CreditGrant.created_at.desc()).all()
    total = sum(grant.total_seconds for grant in grants)
    consumed = sum(grant.consumed_seconds for grant in grants)
    reserved = sum(grant.reserved_seconds for grant in grants)
    available = max(total - consumed - reserved, 0)
    return {
        "subscription": subscription,
        "plan": subscription.plan,
        "total_seconds": total,
        "consumed_seconds": consumed,
        "reserved_seconds": reserved,
        "available_seconds": available,
        "usage_percent": round(((consumed + reserved) / total * 100) if total else 0, 2),
        "grants": grants,
    }


def _transactions(db: Session, operation_id: str, kind: str):
    return db.query(CreditTransaction).filter(
        CreditTransaction.operation_id == operation_id,
        CreditTransaction.type == kind,
    ).all()


def _meeting_transactions(db: Session, meeting_id: int, kind: str):
    return db.query(CreditTransaction).filter(
        CreditTransaction.meeting_id == meeting_id,
        CreditTransaction.type == kind,
    ).all()


def _outstanding_by_grant(db: Session, meeting_id: int) -> dict[str, int]:
    outstanding: dict[str, int] = {}
    for kind, sign in (("reserve", 1), ("consume", -1), ("release", -1)):
        for item in _meeting_transactions(db, meeting_id, kind):
            outstanding[item.credit_grant_id] = outstanding.get(item.credit_grant_id, 0) + sign * item.seconds
    return {grant_id: seconds for grant_id, seconds in outstanding.items() if seconds > 0}


def reserve_meeting_credits(db: Session, meeting: Meeting, duration_seconds: float) -> int:
    seconds = max(1, math.ceil(float(duration_seconds)))
    # Compatibilité avec un déploiement progressif : tant que la migration n'a
    # pas provisionné l'organisation, le traitement reste non bloquant.
    if db.query(Subscription.id).filter(
        Subscription.organization_id == meeting.organization_id,
        Subscription.status == "active",
    ).first() is None:
        return seconds
    consumed = _meeting_transactions(db, meeting.id, "consume")
    if consumed:
        return sum(item.seconds for item in consumed)
    outstanding = _outstanding_by_grant(db, meeting.id)
    if outstanding:
        return sum(outstanding.values())
    cycle = len({item.operation_id for item in _meeting_transactions(db, meeting.id, "reserve")}) + 1
    operation_id = f"meeting:{meeting.id}:cycle:{cycle}"
    grants = usable_grants(db, meeting.organization_id, lock=True)
    available = sum(grant.total_seconds - grant.consumed_seconds - grant.reserved_seconds for grant in grants)
    if available < seconds:
        raise InsufficientCredits(
            "Votre organisation ne dispose pas d’assez de temps pour traiter cet enregistrement."
        )
    remaining = seconds
    for grant in grants:
        amount = min(remaining, grant.total_seconds - grant.consumed_seconds - grant.reserved_seconds)
        if not amount:
            continue
        grant.reserved_seconds += amount
        db.add(CreditTransaction(
            credit_grant_id=grant.id, meeting_id=meeting.id,
            operation_id=operation_id, type="reserve", seconds=amount,
        ))
        remaining -= amount
        if not remaining:
            break
    return seconds


def consume_meeting_credits(db: Session, meeting_id: int) -> int:
    operation_id = f"meeting:{meeting_id}:consume"
    existing = _meeting_transactions(db, meeting_id, "consume")
    if existing:
        return sum(item.seconds for item in existing)
    outstanding = _outstanding_by_grant(db, meeting_id)
    meeting = db.get(Meeting, meeting_id)
    if meeting is None or not outstanding:
        return 0
    total = 0
    for grant_id, amount in outstanding.items():
        grant = db.query(CreditGrant).filter(CreditGrant.id == grant_id).with_for_update().one()
        grant.reserved_seconds -= amount
        grant.consumed_seconds += amount
        db.add(CreditTransaction(
            credit_grant_id=grant.id, meeting_id=meeting_id,
            operation_id=operation_id, type="consume", seconds=amount,
        ))
        total += amount
    if db.query(OrganizationUsageRecord).filter(OrganizationUsageRecord.meeting_id == meeting_id).first() is None:
        db.add(OrganizationUsageRecord(
            organization_id=meeting.organization_id,
            meeting_id=meeting.id,
            operation_key=operation_id,
            measured_seconds=max(1, math.ceil(meeting.audio_duration or total)),
            billable_seconds=total,
        ))
    return total


def release_meeting_credits(db: Session, meeting_id: int) -> int:
    if _meeting_transactions(db, meeting_id, "consume"):
        return 0
    outstanding = _outstanding_by_grant(db, meeting_id)
    if not outstanding:
        return 0
    release_cycle = len({item.operation_id for item in _meeting_transactions(db, meeting_id, "release")}) + 1
    operation_id = f"meeting:{meeting_id}:release:{release_cycle}"
    total = 0
    for grant_id, outstanding_seconds in outstanding.items():
        grant = db.query(CreditGrant).filter(CreditGrant.id == grant_id).with_for_update().one()
        amount = min(outstanding_seconds, grant.reserved_seconds)
        if not amount:
            continue
        grant.reserved_seconds -= amount
        db.add(CreditTransaction(
            credit_grant_id=grant.id, meeting_id=meeting_id,
            operation_id=operation_id, type="release", seconds=amount,
        ))
        total += amount
    return total


def record_pending_payment(db: Session, organization_id: int, *, provider: str, reference: str, provider_payment_id: str | None = None, amount_xof: int, payment_type: str) -> Payment:
    payment = Payment(
        organization_id=organization_id,
        provider=provider,
        provider_reference=reference,
        provider_payment_id=provider_payment_id,
        amount_xof=amount_xof,
        payment_type=payment_type,
        status="pending",
    )
    db.add(payment)
    db.flush()
    return payment


def confirm_payment(db: Session, payment: Payment) -> Payment:
    """Crédite exactement une fois un paiement déjà vérifié par le fournisseur."""
    payment = db.query(Payment).filter(Payment.id == payment.id).with_for_update().one()
    if payment.status == "success":
        return payment
    payment.status = "success"
    payment.paid_at = datetime.utcnow()
    if payment.payment_type == "topup":
        db.add(CreditGrant(
            organization_id=payment.organization_id, payment_id=payment.id,
            source="topup", total_seconds=TOPUP_SECONDS,
        ))
        return payment
    current = active_subscription(db, payment.organization_id, lock=True)
    current.status = "canceled"
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.code == ESSENTIAL_CODE).one()
    subscription = Subscription(
        organization_id=payment.organization_id, plan_id=plan.id,
        status="active", starts_at=datetime.utcnow(),
        ends_at=datetime.utcnow() + timedelta(days=30), auto_renew=False,
    )
    db.add(subscription)
    db.flush()
    payment.subscription_id = subscription.id
    db.add(CreditGrant(
        organization_id=payment.organization_id,
        subscription_id=subscription.id, payment_id=payment.id,
        source="subscription", total_seconds=plan.included_minutes * 60,
        expires_at=subscription.ends_at,
    ))
    return payment


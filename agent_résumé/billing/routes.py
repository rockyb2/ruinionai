import os
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from auth.dependencies import (
    AuthContext,
    get_member_organization_context,
    require_organization_admin,
)
from billing.providers.paystack import (
    PaystackError,
    PaystackProvider,
)
from billing.schemas import (
    BillingUsageRead,
    PaymentInitializeRequest,
    PaymentProviderStatus,
    PaymentRead,
    PaymentSessionRead,
    SubscriptionPlanRead,
)
from billing.service import (
    confirm_payment,
    record_pending_payment,
    usage_snapshot,
)
from database import get_db
from models import Payment, SubscriptionPlan


router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/plans", response_model=list[SubscriptionPlanRead])
def plans(db: Session = Depends(get_db)):
    return db.query(SubscriptionPlan).filter(SubscriptionPlan.is_active.is_(True)).order_by(SubscriptionPlan.price_xof).all()


@router.get("/usage", response_model=BillingUsageRead)
def usage(db: Session = Depends(get_db), auth: AuthContext = Depends(get_member_organization_context)):
    return usage_snapshot(db, auth.membership.organization_id)


@router.get("/payments", response_model=list[PaymentRead])
def payments(db: Session = Depends(get_db), auth: AuthContext = Depends(get_member_organization_context)):
    return db.query(Payment).filter(Payment.organization_id == auth.membership.organization_id).order_by(Payment.created_at.desc()).limit(100).all()


@router.get("/provider", response_model=PaymentProviderStatus)
def provider_status():
    configured = bool(os.getenv("PAYSTACK_SECRET_KEY", "").strip())
    
    return PaymentProviderStatus(
        configured=configured,
        provider="paystack" if configured else None,
        message=(
            "Paystack est configuré en mode test."
            if configured
            else "PAYSTACK_SECRET_KEY n'est pas configurée."
        ),
    )

@router.post("/payments/initialize", response_model=PaymentSessionRead)

def initialize_payment(
    payload: PaymentInitializeRequest,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_organization_admin),
):
    secret_key = os.getenv("PAYSTACK_SECRET_KEY", "").strip()
    frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    
    if not secret_key:
        raise HTTPException(
            status_code=503,
            detail="Paystack n'est pas configuré.",
        )

    if not frontend_url:
        raise HTTPException(
            status_code=503,
            detail="FRONTEND_URL n'est pas configurée.",
        )
        
    plan = (
        db.query(SubscriptionPlan)
        .filter(
            SubscriptionPlan.code == payload.plan_code,
            SubscriptionPlan.is_active.is_(True),
        )
        .first()
    )
    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Cette offre n'existe pas.",
        )

    if plan.price_xof <= 0:
        raise HTTPException(
            status_code=400,
            detail="Cette offre ne nécessite aucun paiement.",
        )

    reference = (
        f"ruinionai-{auth.membership.organization_id}-"
        f"{uuid4().hex}"
    )

    callback_url = f"{frontend_url}/paiement/retour"

    try:
        with PaystackProvider(secret_key) as provider:
            session = provider.initialize(
                email=auth.user.email,
                amount_xof=plan.price_xof,
                reference=reference,
                callback_url=callback_url,
            )
    except PaystackError as error:
        raise HTTPException(
            status_code=502,
            detail="Impossible d'initialiser le paiement Paystack.",
        ) from error

    payment = record_pending_payment(
        db,
        auth.membership.organization_id,
        provider="paystack",
        reference=session.reference,
        amount_xof=plan.price_xof,
        payment_type="subscription",
    )

    db.commit()
    db.refresh(payment)

    return PaymentSessionRead(
        payment_id=payment.id,
        reference=session.reference,
        authorization_url=session.authorization_url,
    )

@router.get("/payments/verify/{reference}",response_model=PaymentRead,)
def verify_payment(
    reference: str,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_organization_admin),
):
    payment = (
        db.query(Payment)
        .filter(
            Payment.provider_reference == reference,
            Payment.organization_id
            == auth.membership.organization_id,
        )
        .first()
    )
    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Paiement introuvable.",
        )

    # L'idempotence empêche de créditer deux fois le même paiement.
    if payment.status == "success":
        return payment

    try:
        with PaystackProvider() as provider:
            verified = provider.verify(reference)
    except PaystackError as error:
        raise HTTPException(
            status_code=502,
            detail="Impossible de vérifier le paiement Paystack.",
        ) from error

    if not verified.successful:
        raise HTTPException(
            status_code=409,
            detail="Le paiement n'est pas encore confirmé.",
        )

    if verified.reference != payment.provider_reference:
        raise HTTPException(
            status_code=409,
            detail="La référence du paiement ne correspond pas.",
        )

    if verified.currency != payment.currency:
        raise HTTPException(
            status_code=409,
            detail="La devise du paiement ne correspond pas.",
        )

    if verified.amount_xof != payment.amount_xof:
        raise HTTPException(
            status_code=409,
            detail="Le montant du paiement ne correspond pas.",
        )

    payment = confirm_payment(db, payment)

    db.commit()
    db.refresh(payment)

    return payment

@router.post("/webhooks/paystack")
def paystack_webhook():
    pass

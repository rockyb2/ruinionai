import json
import os
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from auth.dependencies import AuthContext, get_member_organization_context, require_organization_admin
from billing.providers.jeko import JekoError, JekoProvider
from billing.schemas import (
    BillingUsageRead, PaymentInitializeRequest, PaymentProviderStatus,
    PaymentRead, PaymentSessionRead, SubscriptionPlanRead,
)
from billing.service import confirm_payment, record_pending_payment, usage_snapshot
from database import get_db
from models import Payment, SubscriptionPlan


router = APIRouter(prefix="/billing", tags=["billing"])


def _jeko_configuration() -> dict[str, str]:
    return {
        name: os.getenv(name, "").strip()
        for name in ("JEKO_API_KEY", "JEKO_API_KEY_ID", "JEKO_STORE_ID", "JEKO_WEBHOOK_SECRET")
    }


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
    configuration = _jeko_configuration()
    missing = [name for name, value in configuration.items() if not value]
    configured = not missing
    return PaymentProviderStatus(
        configured=configured,
        provider="jeko" if configured else None,
        message="Jèko est configuré." if configured else f"Configuration Jèko incomplète : {', '.join(missing)}.",
    )


@router.post("/payments/initialize", response_model=PaymentSessionRead)
def initialize_payment(
    payload: PaymentInitializeRequest,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_organization_admin),
):
    configuration = _jeko_configuration()
    frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if any(not value for value in configuration.values()):
        raise HTTPException(status_code=503, detail="Jèko n'est pas configuré.")
    if not frontend_url:
        raise HTTPException(status_code=503, detail="FRONTEND_URL n'est pas configurée.")

    plan = db.query(SubscriptionPlan).filter(
        SubscriptionPlan.code == payload.plan_code,
        SubscriptionPlan.is_active.is_(True),
    ).first()
    if plan is None:
        raise HTTPException(status_code=404, detail="Cette offre n'existe pas.")
    if plan.price_xof <= 0:
        raise HTTPException(status_code=400, detail="Cette offre ne nécessite aucun paiement.")

    reference = f"ruinionai-{auth.membership.organization_id}-{uuid4().hex}"
    callback_url = f"{frontend_url}/paiement/retour"
    try:
        with JekoProvider(
            configuration["JEKO_API_KEY"], configuration["JEKO_API_KEY_ID"], configuration["JEKO_STORE_ID"]
        ) as provider:
            session = provider.initialize(
                email=auth.user.email,
                amount_xof=plan.price_xof,
                reference=reference,
                callback_url=callback_url,
                payment_method=payload.payment_method,
            )
    except JekoError as error:
        raise HTTPException(status_code=502, detail="Impossible d'initialiser le paiement Jèko.") from error

    payment = record_pending_payment(
        db, auth.membership.organization_id,
        provider="jeko", reference=session.reference,
        provider_payment_id=session.access_code,
        amount_xof=plan.price_xof, payment_type="subscription",
    )
    db.commit()
    db.refresh(payment)
    return PaymentSessionRead(
        payment_id=payment.id, reference=session.reference,
        authorization_url=session.authorization_url,
    )


@router.get("/payments/verify/{reference}", response_model=PaymentRead)
def verify_payment(
    reference: str,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_organization_admin),
):
    payment = db.query(Payment).filter(
        Payment.provider == "jeko",
        Payment.provider_reference == reference,
        Payment.organization_id == auth.membership.organization_id,
    ).first()
    if payment is None:
        raise HTTPException(status_code=404, detail="Paiement introuvable.")
    if payment.status == "success":
        return payment
    if not payment.provider_payment_id:
        raise HTTPException(status_code=409, detail="L'identifiant Jèko du paiement est absent.")

    try:
        with JekoProvider() as provider:
            verified = provider.verify(payment.provider_payment_id, expected_reference=reference)
    except JekoError as error:
        raise HTTPException(status_code=502, detail="Impossible de vérifier le paiement Jèko.") from error

    if not verified.successful:
        raise HTTPException(status_code=409, detail="Le paiement n'est pas encore confirmé.")
    if verified.reference != payment.provider_reference:
        raise HTTPException(status_code=409, detail="La référence du paiement ne correspond pas.")
    if verified.currency != payment.currency:
        raise HTTPException(status_code=409, detail="La devise du paiement ne correspond pas.")
    if verified.amount_xof != payment.amount_xof:
        raise HTTPException(status_code=409, detail="Le montant du paiement ne correspond pas.")

    payment = confirm_payment(db, payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.post("/webhooks/jeko")
async def jeko_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    signature = request.headers.get("Jeko-Signature", "")
    event = request.headers.get("Jeko-Event", "")
    if not JekoProvider.verify_webhook(raw_body, signature):
        raise HTTPException(status_code=401, detail="Signature Jèko invalide.")
    if event != "TRANSACTION_COMPLETED":
        return {"received": True}

    try:
        payload = json.loads(raw_body)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail="Payload Jèko invalide.") from error

    details = payload.get("transactionDetails", {})
    reference = details.get("reference") if isinstance(details, dict) else None
    payment_request_id = details.get("id") if isinstance(details, dict) else None
    if not isinstance(reference, str) or not reference:
        raise HTTPException(status_code=400, detail="Référence Jèko absente.")

    payment = db.query(Payment).filter(
        Payment.provider == "jeko", Payment.provider_reference == reference,
    ).first()
    if payment is None:
        raise HTTPException(status_code=404, detail="Paiement introuvable.")

    amount = payload.get("amount", {})
    try:
        amount_cents = int(amount.get("amount", 0))
    except (AttributeError, TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail="Montant Jèko invalide.") from error

    valid = (
        payload.get("transactionType") == "payment"
        and payload.get("status") == "success"
        and payload.get("storeId") == os.getenv("JEKO_STORE_ID", "").strip()
        and payment_request_id == payment.provider_payment_id
        and isinstance(amount, dict)
        and amount.get("currency") == payment.currency
        and amount_cents == payment.amount_xof * 100
    )
    if not valid:
        raise HTTPException(status_code=409, detail="Les données du paiement Jèko ne correspondent pas.")

    confirm_payment(db, payment)
    db.commit()
    return {"received": True}

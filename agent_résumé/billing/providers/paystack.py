"""Intégration serveur Paystack pour les paiements RuinionAI."""

import hashlib
import hmac
import os
import re
from typing import Any

import httpx

from billing.providers.base import PaymentSession, VerifiedPayment


PAYSTACK_API_URL = "https://api.paystack.co"
XOF_MULTIPLIER = 100
SIGNATURE_PATTERN = re.compile(r"^[0-9a-f]{128}$")


class PaystackError(RuntimeError):
    """Erreur Paystack présentable sans exposer de données sensibles."""


class PaystackProvider:
    name = "paystack"

    def __init__(self, secret_key: str | None = None):
        self.secret_key = (
            secret_key or os.getenv("PAYSTACK_SECRET_KEY", "")
        ).strip()

        if not self.secret_key:
            raise PaystackError(
                "PAYSTACK_SECRET_KEY n'est pas configurée."
            )

        self.client = httpx.Client(
            base_url=PAYSTACK_API_URL,
            timeout=httpx.Timeout(20.0, connect=10.0),
            headers={
                "Authorization": f"Bearer {self.secret_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

    def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> dict:
        try:
            response = self.client.request(method, endpoint, **kwargs)
        except httpx.TimeoutException as error:
            raise PaystackError(
                "Paystack n'a pas répondu dans le délai prévu."
            ) from error
        except httpx.HTTPError as error:
            raise PaystackError(
                "Impossible de contacter Paystack."
            ) from error

        try:
            payload = response.json()
        except ValueError as error:
            raise PaystackError(
                "Paystack a renvoyé une réponse non valide."
            ) from error

        if response.is_error or payload.get("status") is not True:
            # Ne pas transmettre le corps complet de Paystack au frontend.
            message = payload.get("message")
            raise PaystackError(
                message
                if isinstance(message, str)
                else "La requête Paystack a échoué."
            )

        data = payload.get("data")

        if not isinstance(data, dict):
            raise PaystackError(
                "La réponse Paystack ne contient aucune donnée."
            )

        return data

    def initialize(
        self,
        *,
        email: str,
        amount_xof: int,
        reference: str,
        callback_url: str,
    ) -> PaymentSession:
        if amount_xof <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")

        # Paystack exige de multiplier les montants XOF par 100.
        amount_subunit = amount_xof * XOF_MULTIPLIER

        data = self._request(
            "POST",
            "/transaction/initialize",
            json={
                "email": email,
                "amount": str(amount_subunit),
                "currency": "XOF",
                "reference": reference,
                "callback_url": callback_url,
                # Ne pas limiter les canaux ici : Paystack affichera
                # ceux qui sont activés pour le compte ivoirien.
            },
        )

        returned_reference = data.get("reference")
        authorization_url = data.get("authorization_url")
        access_code = data.get("access_code")

        if (
            returned_reference != reference
            or not isinstance(authorization_url, str)
            or not isinstance(access_code, str)
        ):
            raise PaystackError(
                "La session de paiement Paystack est incomplète."
            )

        return PaymentSession(
            reference=returned_reference,
            authorization_url=authorization_url,
            access_code=access_code,
        )

    def verify(self, reference: str) -> VerifiedPayment:
        if not reference:
            raise ValueError("La référence du paiement est obligatoire.")

        data = self._request(
            "GET",
            f"/transaction/verify/{reference}",
        )

        returned_reference = str(data.get("reference", ""))
        currency = str(data.get("currency", "")).upper()

        try:
            amount_subunit = int(data.get("amount", 0))
        except (TypeError, ValueError) as error:
            raise PaystackError(
                "Le montant renvoyé par Paystack est invalide."
            ) from error

        amount_is_valid = (
            amount_subunit > 0
            and amount_subunit % XOF_MULTIPLIER == 0
        )

        amount_xof = (
            amount_subunit // XOF_MULTIPLIER
            if amount_is_valid
            else 0
        )

        successful = (
            data.get("status") == "success"
            and returned_reference == reference
            and currency == "XOF"
            and amount_is_valid
        )

        return VerifiedPayment(
            reference=returned_reference,
            amount_xof=amount_xof,
            currency=currency,
            successful=successful,
        )

    def verify_webhook(
        self,
        raw_body: bytes,
        signature: str,
    ) -> bool:
        """
        Vérifie l'ancien header x-paystack-signature avec la clé secrète.

        Lorsqu'un Webhook Signing Secret whsec_ sera disponible,
        il faudra également gérer le nouveau header Paystack-Signature.
        """
        normalized_signature = signature.strip().lower()

        if not SIGNATURE_PATTERN.fullmatch(normalized_signature):
            return False

        expected_signature = hmac.new(
            self.secret_key.encode("utf-8"),
            raw_body,
            hashlib.sha512,
        ).hexdigest()

        return hmac.compare_digest(
            expected_signature,
            normalized_signature,
        )

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
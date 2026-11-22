"""Intégration serveur de Jèko Checkout pour les paiements RuinionAI."""

import hashlib
import hmac
import os
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from billing.providers.base import PaymentSession, VerifiedPayment


JEKO_API_URL = "https://api.jeko.africa"
XOF_MULTIPLIER = 100
SIGNATURE_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class JekoError(RuntimeError):
    """Erreur Jèko présentable sans exposer de données sensibles."""


def _callback_url(url: str, *, reference: str, result: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update({"reference": reference, "result": result})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


class JekoProvider:
    name = "jeko"

    def __init__(
        self,
        api_key: str | None = None,
        api_key_id: str | None = None,
        store_id: str | None = None,
    ):
        self.api_key = (api_key or os.getenv("JEKO_API_KEY", "")).strip()
        self.api_key_id = (api_key_id or os.getenv("JEKO_API_KEY_ID", "")).strip()
        self.store_id = (store_id or os.getenv("JEKO_STORE_ID", "")).strip()

        missing = [
            name
            for name, value in (
                ("JEKO_API_KEY", self.api_key),
                ("JEKO_API_KEY_ID", self.api_key_id),
                ("JEKO_STORE_ID", self.store_id),
            )
            if not value
        ]
        if missing:
            raise JekoError(f"Configuration Jèko incomplète : {', '.join(missing)}.")

        self.client = httpx.Client(
            base_url=JEKO_API_URL,
            timeout=httpx.Timeout(20.0, connect=10.0),
            headers={
                "X-API-KEY": self.api_key,
                "X-API-KEY-ID": self.api_key_id,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

    def _request(self, method: str, endpoint: str, **kwargs: Any) -> dict:
        try:
            response = self.client.request(method, endpoint, **kwargs)
        except httpx.TimeoutException as error:
            raise JekoError("Jèko n'a pas répondu dans le délai prévu.") from error
        except httpx.HTTPError as error:
            raise JekoError("Impossible de contacter Jèko.") from error

        try:
            payload = response.json()
        except ValueError as error:
            raise JekoError("Jèko a renvoyé une réponse non valide.") from error

        if response.is_error or not isinstance(payload, dict):
            # Le détail du fournisseur peut contenir des données techniques : il
            # reste volontairement côté serveur.
            raise JekoError("La requête Jèko a échoué.")
        return payload

    def initialize(
        self,
        *,
        email: str,
        amount_xof: int,
        reference: str,
        callback_url: str,
        payment_method: str = "wave",
    ) -> PaymentSession:
        del email  # Jèko n'utilise pas l'e-mail pour créer une demande.
        if amount_xof <= 0:
            raise ValueError("Le montant doit être supérieur à zéro.")

        data = self._request(
            "POST",
            "/partner_api/payment_requests",
            json={
                "storeId": self.store_id,
                "amountCents": amount_xof * XOF_MULTIPLIER,
                "currency": "XOF",
                "reference": reference,
                "paymentDetails": {
                    "type": "redirect",
                    "data": {
                        "paymentMethod": payment_method,
                        "successUrl": _callback_url(
                            callback_url, reference=reference, result="success"
                        ),
                        "errorUrl": _callback_url(
                            callback_url, reference=reference, result="error"
                        ),
                    },
                },
            },
        )

        payment_request_id = data.get("id")
        returned_reference = data.get("reference")
        redirect_url = data.get("redirectUrl")
        if (
            returned_reference != reference
            or not isinstance(payment_request_id, str)
            or not payment_request_id
            or not isinstance(redirect_url, str)
            or not redirect_url.startswith("https://")
        ):
            raise JekoError("La session de paiement Jèko est incomplète.")

        return PaymentSession(
            reference=returned_reference,
            authorization_url=redirect_url,
            access_code=payment_request_id,
        )

    def verify(self, payment_request_id: str, *, expected_reference: str) -> VerifiedPayment:
        if not payment_request_id or not expected_reference:
            raise ValueError("Les identifiants du paiement sont obligatoires.")

        data = self._request(
            "GET", f"/partner_api/payment_requests/{payment_request_id}"
        )
        returned_reference = str(data.get("reference", ""))
        transaction = data.get("transaction")
        amount = transaction.get("amount", {}) if isinstance(transaction, dict) else {}
        currency = str(amount.get("currency", "")).upper()
        try:
            amount_cents = int(amount.get("amount", 0))
        except (TypeError, ValueError) as error:
            raise JekoError("Le montant renvoyé par Jèko est invalide.") from error

        amount_is_valid = amount_cents > 0 and amount_cents % XOF_MULTIPLIER == 0
        return VerifiedPayment(
            reference=returned_reference,
            amount_xof=amount_cents // XOF_MULTIPLIER if amount_is_valid else 0,
            currency=currency,
            successful=(
                data.get("id") == payment_request_id
                and data.get("storeId") == self.store_id
                and data.get("status") == "success"
                and returned_reference == expected_reference
                and currency == "XOF"
                and amount_is_valid
            ),
        )

    @staticmethod
    def verify_webhook(raw_body: bytes, signature: str, secret: str | None = None) -> bool:
        webhook_secret = (secret or os.getenv("JEKO_WEBHOOK_SECRET", "")).strip()
        normalized_signature = signature.strip().lower()
        if not webhook_secret or not SIGNATURE_PATTERN.fullmatch(normalized_signature):
            return False
        expected = hmac.new(
            webhook_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, normalized_signature)

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

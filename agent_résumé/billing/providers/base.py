"""Contrat à implémenter pour connecter Paystack ou un autre prestataire."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PaymentSession:
    reference: str
    authorization_url: str
    access_code: str


@dataclass(frozen=True)
class VerifiedPayment:
    reference: str
    amount_xof: int
    currency: str
    successful: bool


class PaymentProvider(Protocol):
    name: str

    def initialize(self, *, email: str, amount_xof: int, reference: str, callback_url: str) -> PaymentSession:
        """Crée une session chez le fournisseur. Le montant reste exprimé en XOF."""

    def verify(self, reference: str) -> VerifiedPayment:
        """Vérifie côté serveur le statut, le montant et la devise."""

    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        """Valide la signature du corps brut avant tout traitement."""


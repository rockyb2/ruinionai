class BillingError(RuntimeError):
    """Erreur métier affichable sans exposer de détail technique."""


class InsufficientCredits(BillingError):
    pass


class MemberLimitReached(BillingError):
    pass


class PaymentProviderNotConfigured(BillingError):
    pass


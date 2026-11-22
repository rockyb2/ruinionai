import hashlib
import hmac
import json
import unittest

import httpx

from billing.providers.jeko import JekoProvider


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def request(self, method, endpoint, **kwargs):
        self.requests.append((method, endpoint, kwargs))
        return self.responses.pop(0)

    def close(self):
        pass


def response(status_code, payload):
    return httpx.Response(
        status_code,
        json=payload,
        request=httpx.Request("GET", "https://api.jeko.africa/test"),
    )


class JekoProviderTests(unittest.TestCase):
    def provider(self, *responses):
        provider = JekoProvider("api-key", "key-id", "store-id")
        provider.client.close()
        provider.client = FakeClient(responses)
        return provider

    def test_initialize_uses_xof_cents_and_safe_callbacks(self):
        provider = self.provider(response(200, {
            "id": "request-id",
            "reference": "ruinionai-1-reference",
            "status": "pending",
            "redirectUrl": "https://pay.jeko.africa/pay_request/pr/request-id",
        }))

        session = provider.initialize(
            email="owner@example.com",
            amount_xof=5000,
            reference="ruinionai-1-reference",
            callback_url="https://app.ruinionai.com/paiement/retour",
            payment_method="wave",
        )

        self.assertEqual(session.access_code, "request-id")
        payload = provider.client.requests[0][2]["json"]
        self.assertEqual(payload["amountCents"], 500000)
        self.assertEqual(payload["paymentDetails"]["data"]["paymentMethod"], "wave")
        self.assertIn("result=success", payload["paymentDetails"]["data"]["successUrl"])
        self.assertIn("reference=ruinionai-1-reference", payload["paymentDetails"]["data"]["successUrl"])

    def test_verify_checks_store_reference_currency_and_amount(self):
        provider = self.provider(response(200, {
            "id": "request-id",
            "storeId": "store-id",
            "reference": "ruinionai-1-reference",
            "status": "success",
            "transaction": {
                "amount": {"amount": 500000, "currency": "XOF"},
                "status": "success",
            },
        }))

        verified = provider.verify("request-id", expected_reference="ruinionai-1-reference")
        self.assertTrue(verified.successful)
        self.assertEqual(verified.amount_xof, 5000)

    def test_webhook_signature_uses_raw_body_and_sha256(self):
        raw_body = json.dumps({"status": "success"}, separators=(",", ":")).encode()
        signature = hmac.new(b"webhook-secret", raw_body, hashlib.sha256).hexdigest()
        self.assertTrue(JekoProvider.verify_webhook(raw_body, signature, "webhook-secret"))
        self.assertFalse(JekoProvider.verify_webhook(raw_body + b" ", signature, "webhook-secret"))


if __name__ == "__main__":
    unittest.main()

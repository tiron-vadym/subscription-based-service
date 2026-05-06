import json
import hmac
import hashlib
import time

from app.core.config import settings


def generate_stripe_signature(payload: str, secret: str, timestamp: int | None = None) -> str:
    if timestamp is None:
        timestamp = int(time.time())

    signed_content = f"{timestamp}.{payload}"
    signature = hmac.new(
        secret.encode("utf-8"),
        signed_content.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return f"t={timestamp},v1={signature}"


def create_checkout_session_payload(
    checkout_session_id: str,
    subscription_id: int,
    user_id: int,
    amount: int = 1000,
) -> str:
    payload = {
        "id": f"evt_{int(time.time())}",
        "object": "event",
        "type": "checkout.session.completed",
        "created": int(time.time()),
        "data": {
            "object": {
                "id": checkout_session_id,
                "object": "checkout.session",
                "payment_intent": f"pi_test_{subscription_id}",
                "amount_total": amount,
                "currency": "usd",
                "customer_email": f"user+{user_id}@example.com",
                "metadata": {
                    "subscription_id": str(subscription_id),
                    "period": "monthly",
                },
            }
        },
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def create_payment_failed_payload(checkout_session_id: str) -> str:
    payload = {
        "id": f"evt_failed_{int(time.time())}",
        "object": "event",
        "type": "payment_intent.payment_failed",
        "created": int(time.time()),
        "data": {
            "object": {
                "id": f"pi_test_failed_{int(time.time())}",
                "object": "payment_intent",
                "metadata": {
                    "checkout_session_id": checkout_session_id,
                },
            }
        },
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


class TestCheckoutSessionWebhook:
    def test_valid_checkout_session_completed_webhook(self, client):
        checkout_id = "cs_test_12345"
        sub_id = 999
        user_id = 100001

        payload = create_checkout_session_payload(
            checkout_session_id=checkout_id,
            subscription_id=sub_id,
            user_id=user_id,
            amount=2999,
        )

        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET)

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code == 200
        assert response.json()["received"] is True

    def test_invalid_signature_rejected(self, client):
        checkout_id = "cs_test_invalid"
        sub_id = 888
        user_id = 100002

        payload = create_checkout_session_payload(
            checkout_session_id=checkout_id,
            subscription_id=sub_id,
            user_id=user_id,
        )

        wrong_secret = "invalid_secret_key"
        signature = generate_stripe_signature(payload, wrong_secret)

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code == 400
        assert "Invalid webhook signature" in response.json().get("detail", "")

    def test_missing_signature_header_rejected(self, client):
        checkout_id = "cs_test_nosig"
        sub_id = 777
        user_id = 100003

        payload = create_checkout_session_payload(
            checkout_session_id=checkout_id,
            subscription_id=sub_id,
            user_id=user_id,
        )

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={},
        )

        assert response.status_code == 400
        assert "Stripe-Signature header is required" in response.json().get("detail", "")

    def test_duplicate_webhook_idempotent(self, client):
        checkout_id = "cs_test_dupe"
        sub_id = 666
        user_id = 100004

        payload = create_checkout_session_payload(
            checkout_session_id=checkout_id,
            subscription_id=sub_id,
            user_id=user_id,
        )

        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET)
        headers = {"Stripe-Signature": signature}

        response1 = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers=headers,
        )
        assert response1.status_code == 200
        assert response1.json()["received"] is True

        response2 = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers=headers,
        )

        assert response2.status_code == 200
        result = response2.json()
        assert result["received"] is True
        assert result.get("duplicate") is True


class TestPaymentFailedWebhook:
    def test_payment_failed_webhook(self, client):
        checkout_id = "cs_test_failed_555"

        payload = create_payment_failed_payload(checkout_session_id=checkout_id)
        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET)

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code == 200
        assert response.json()["received"] is True


class TestWebhookEdgeCases:
    def test_malformed_json_payload(self, client):
        malformed_payload = b"not valid json"
        signature = generate_stripe_signature(
            malformed_payload.decode("utf-8"), settings.STRIPE_WEBHOOK_SECRET
        )

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=malformed_payload,
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code >= 400

    def test_webhook_without_event_id(self, client):
        payload_dict = {
            "object": "event",
            "type": "checkout.session.completed",
            "created": int(time.time()),
            "data": {"object": {"id": "cs_test"}},
        }
        payload = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET)

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code == 400
        assert "Malformed event" in response.json().get("detail", "")

    def test_webhook_without_event_type(self, client):
        payload_dict = {
            "id": f"evt_notype_{int(time.time())}",
            "object": "event",
            "created": int(time.time()),
            "data": {"object": {"id": "cs_test"}},
        }
        payload = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET)

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": signature},
        )

        assert response.status_code == 400
        assert "Malformed event" in response.json().get("detail", "")

    def test_timestamp_signature_mismatch(self, client):
        checkout_id = "cs_test_badtime"
        sub_id = 555
        user_id = 100005

        payload = create_checkout_session_payload(
            checkout_session_id=checkout_id,
            subscription_id=sub_id,
            user_id=user_id,
        )

        current_time = int(time.time())
        signature = generate_stripe_signature(payload, settings.STRIPE_WEBHOOK_SECRET, current_time)

        wrong_timestamp_sig = f"t={current_time - 1000},v1=" + signature.split("v1=")[1]

        response = client.post(
            "/api/v1/webhooks/stripe",
            content=payload.encode("utf-8"),
            headers={"Stripe-Signature": wrong_timestamp_sig},
        )

        assert response.status_code >= 400

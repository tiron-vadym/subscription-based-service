from sqlalchemy import select
from sqlalchemy.orm import Session

import app.db as db_module
from app.models import EmailLog, Payment, Subscription, SubscriptionStatus


def test_webhook_checkout_completed_activates_subscription(client, monkeypatch, patch_checkout_session):
    patch_checkout_session("cs_webhook_1")

    def fake_construct_webhook_event(payload, signature):
        return {
            "id": "evt_123",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_webhook_1",
                    "payment_intent": "pi_123",
                    "amount_total": 1200,
                    "currency": "usd",
                }
            },
        }

    monkeypatch.setattr("app.api.v1.webhooks.construct_webhook_event", fake_construct_webhook_event)

    created = client.post(
        "/api/v1/subscriptions/checkout",
        json={"tier_id": 2, "period": "monthly"},
        headers={"X-User-Id": "10"},
    )
    assert created.status_code == 200

    webhook_response = client.post(
        "/api/v1/webhooks/stripe",
        content=b"{}",
        headers={"Stripe-Signature": "test_signature"},
    )
    assert webhook_response.status_code == 200

    with Session(db_module.engine) as session:
        subscription = session.execute(
            select(Subscription).where(Subscription.current_checkout_session_id == "cs_webhook_1")
        ).scalars().first()
        assert subscription is not None
        assert subscription.status == SubscriptionStatus.active

        payment = session.execute(
            select(Payment).where(Payment.checkout_session_id == "cs_webhook_1")
        ).scalars().first()
        assert payment is not None
        assert payment.status == "succeeded"
        assert payment.provider_payment_id == "pi_123"

        emails = session.execute(select(EmailLog)).scalars().all()
        assert any("payment succeeded" in email.subject.lower() for email in emails)

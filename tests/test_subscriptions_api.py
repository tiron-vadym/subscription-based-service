from sqlalchemy import select
from sqlalchemy.orm import Session

import app.db as db_module
from app.models import EmailLog, SubscriptionStatus


def test_create_checkout_returns_url(client, patch_checkout_session):
    patch_checkout_session("cs_test_123")

    response = client.post(
        "/api/v1/subscriptions/checkout",
        json={"tier_id": 1, "period": "monthly"},
        headers={"X-User-Id": "1"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["checkout_session_id"] == "cs_test_123"
    assert payload["checkout_url"].startswith("https://")


def test_cancel_subscription_creates_email_log(client, patch_checkout_session):
    patch_checkout_session("cs_test_cancel")

    created = client.post(
        "/api/v1/subscriptions/checkout",
        json={"tier_id": 1, "period": "weekly"},
        headers={"X-User-Id": "2"},
    )
    sub_id = created.json()["subscription_id"]

    cancelled = client.post(f"/api/v1/subscriptions/{sub_id}/cancel", headers={"X-User-Id": "2"})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == SubscriptionStatus.cancelled.value

    with Session(db_module.engine) as session:
        logs = session.execute(select(EmailLog)).scalars().all()
        assert len(logs) >= 1
        assert "cancelled" in logs[-1].subject.lower()

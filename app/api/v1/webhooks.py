import logging

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app import crud
from app.db import get_session
from app.services.emailer import build_payment_success_email
from app.services.payment import construct_webhook_event
from app.tasks.analytics_tasks import enqueue_analytics_event
from app.tasks.email_tasks import enqueue_email

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    session: Session = Depends(get_session),
):
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Stripe-Signature header is required")

    payload = await request.body()

    try:
        event = construct_webhook_event(payload=payload, signature=stripe_signature)
    except stripe.SignatureVerificationError as exc:
        logger.warning("Invalid webhook signature: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid webhook signature") from exc
    except RuntimeError as exc:
        logger.error("Stripe webhook misconfiguration: %s", exc)
        raise HTTPException(status_code=503, detail="Webhook misconfigured") from exc
    except Exception as exc:
        logger.exception("Webhook payload rejected: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid webhook payload") from exc

    event_id = event.get("id")
    event_type = event.get("type")
    if not event_id or not event_type:
        raise HTTPException(status_code=400, detail="Malformed event")

    if crud.is_webhook_event_processed(session, event_id):
        return {"received": True, "duplicate": True}

    if event_type == "checkout.session.completed":
        session_obj = event["data"]["object"]
        checkout_session_id = session_obj["id"]
        provider_subscription_id = session_obj.get("subscription")
        provider_payment_id = session_obj.get("payment_intent")
        amount_total = (session_obj.get("amount_total") or 0) / 100
        currency = (session_obj.get("currency") or "usd").upper()

        logger.info("checkout.session.completed webhook received: checkout_session_id=%s", checkout_session_id)

        sub = crud.activate_subscription_by_checkout_session(session, checkout_session_id)
        if not sub:
            logger.warning("subscription_not_found for checkout_session=%s", checkout_session_id)
            crud.mark_webhook_event_processed(session, event_id=event_id, event_type=event_type)
            return {"received": True, "warning": "subscription not found"}
        if sub.id is None:
            raise HTTPException(status_code=500, detail="Subscription is invalid")

        if provider_subscription_id and not sub.provider_subscription_id:
            sub.provider_subscription_id = provider_subscription_id
            session.add(sub)
            session.commit()
            session.refresh(sub)

        payment = crud.upsert_payment_for_checkout(
            session,
            checkout_session_id=checkout_session_id,
            subscription_id=sub.id,
            user_id=sub.user_id,
            provider_payment_id=provider_payment_id,
            provider_event_id=event_id,
            amount=amount_total,
            currency=currency,
            status="succeeded",
        )

        tier = crud.get_tier(session, sub.tier_id)
        to_email = f"user+{sub.user_id}@example.com"

        task_id = payment.success_email_task_id
        if not task_id:
            subject, body = build_payment_success_email(
                to_email=to_email,
                subscription_id=sub.id,
                tier_name=tier.name if tier else "Unknown",
                period=sub.period.value,
                amount=payment.amount,
                currency=payment.currency,
            )
            task_id = enqueue_email(to_email=to_email, subject=subject, body=body)

        if task_id and payment.id and not payment.success_email_task_id:
            payment.success_email_task_id = task_id
            session.add(payment)
            session.commit()

        enqueue_analytics_event(
            "payment_succeeded",
            provider="stripe",
            user_id=sub.user_id,
            subscription_id=sub.id,
            checkout_session_id=checkout_session_id,
            amount=payment.amount,
            currency=payment.currency,
        )

        logger.info(
            "payment_succeeded sub_id=%s user_id=%s checkout_session=%s",
            sub.id,
            sub.user_id,
            checkout_session_id,
        )

    elif event_type in ("checkout.session.expired", "payment_intent.payment_failed"):
        session_obj = event["data"]["object"]
        checkout_session_id = session_obj.get("id") or session_obj.get("metadata", {}).get("checkout_session_id")
        if checkout_session_id:
            crud.upsert_payment_for_checkout(
                session,
                checkout_session_id=checkout_session_id,
                subscription_id=None,
                user_id=None,
                provider_payment_id=None,
                provider_event_id=event_id,
                amount=0,
                currency="USD",
                status="failed",
            )
        enqueue_analytics_event(
            "payment_failed",
            provider="stripe",
            checkout_session_id=checkout_session_id,
            event_type=event_type,
        )

        logger.info("payment_failed event=%s checkout_session=%s", event_type, checkout_session_id)

    crud.mark_webhook_event_processed(session, event_id=event_id, event_type=event_type)
    return {"received": True}

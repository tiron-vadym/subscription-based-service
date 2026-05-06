import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import get_demo_user_id
from app.db import get_session
from app.models import Subscription
from app.schemas import (
    CheckoutSessionResponse,
    SubscriptionChangeTier,
    SubscriptionCreate,
    SubscriptionRead,
)
from app.services.emailer import build_cancellation_email
from app.services.payment import (
    cancel_provider_subscription,
    change_provider_subscription_tier,
    create_checkout_session,
    get_subscription_amount,
)
from app.tasks.analytics_tasks import enqueue_analytics_event
from app.tasks.email_tasks import enqueue_email

router = APIRouter()
logger = logging.getLogger(__name__)


def _serialize_subscription(sub: Subscription) -> SubscriptionRead:
    return SubscriptionRead.model_validate(sub)


@router.post("/checkout", response_model=CheckoutSessionResponse)
def create_checkout(
    request: Request,
    data: SubscriptionCreate,
    user_id: int = Depends(get_demo_user_id),
    session: Session = Depends(get_session),
):
    user = crud.ensure_user(session, user_id=user_id)

    tier = crud.get_tier(session, data.tier_id)
    if not tier:
        raise HTTPException(status_code=404, detail="Tier not found")

    sub = crud.create_subscription(session, user_id=user_id, tier_id=data.tier_id, period=data.period)
    if sub.id is None:
        raise HTTPException(status_code=500, detail="Subscription creation failed")
    amount = get_subscription_amount(tier=tier, period=data.period)

    enqueue_analytics_event(
        "checkout_started",
        user_id=user_id,
        subscription_id=sub.id,
        tier_id=data.tier_id,
        period=data.period.value,
        amount=amount,
    )

    checkout = create_checkout_session(
        subscription_id=sub.id,
        user_email=user.email or f"user+{user_id}@example.com",
        tier_name=tier.name,
        period=data.period,
        amount=amount,
    )

    crud.set_checkout_session(session, subscription_id=sub.id, checkout_session_id=checkout.id)
    crud.upsert_payment_for_checkout(
        session,
        checkout_session_id=checkout.id,
        subscription_id=sub.id,
        user_id=user_id,
        provider_payment_id=None,
        provider_event_id=None,
        amount=amount,
        currency="USD",
        status="pending",
    )

    return CheckoutSessionResponse(
        subscription_id=sub.id,
        checkout_session_id=checkout.id,
        checkout_url=checkout.url,
    )


@router.get("/current", response_model=SubscriptionRead | None)
def get_current(
    user_id: int = Depends(get_demo_user_id),
    session: Session = Depends(get_session),
):
    sub = crud.get_current_subscription_for_user(session, user_id)
    if not sub:
        return None
    return _serialize_subscription(sub)


@router.post("/{subscription_id}/change", response_model=SubscriptionRead)
def change_subscription(
    subscription_id: int,
    payload: SubscriptionChangeTier,
    user_id: int = Depends(get_demo_user_id),
    session: Session = Depends(get_session),
):
    tier = crud.get_tier(session, payload.new_tier_id)
    if not tier:
        raise HTTPException(status_code=404, detail="Tier not found")

    sub_current = session.get(Subscription, subscription_id)
    if not sub_current or sub_current.user_id != user_id:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if not sub_current.provider_subscription_id:
        raise HTTPException(status_code=409, detail="Subscription is not linked to payment provider yet")

    amount = get_subscription_amount(tier=tier, period=sub_current.period)
    try:
        change_provider_subscription_tier(
            provider_subscription_id=sub_current.provider_subscription_id,
            tier_name=tier.name,
            period=sub_current.period,
            amount=amount,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Failed to change Stripe subscription tier: %s", exc)
        raise HTTPException(status_code=502, detail="Failed to change tier with provider") from exc

    sub = crud.change_subscription_tier(session, subscription_id, payload.new_tier_id, user_id=user_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    enqueue_analytics_event(
        "subscription_tier_changed",
        user_id=user_id,
        subscription_id=sub.id,
        new_tier_id=payload.new_tier_id,
    )

    logger.info(
        "subscription_changed user_id=%s sub_id=%s new_tier_id=%s",
        user_id,
        sub.id,
        payload.new_tier_id,
    )
    return _serialize_subscription(sub)


@router.post("/{subscription_id}/cancel", response_model=SubscriptionRead)
def cancel_subscription(
    subscription_id: int,
    user_id: int = Depends(get_demo_user_id),
    session: Session = Depends(get_session),
):
    sub_before = session.get(Subscription, subscription_id)
    if not sub_before or sub_before.user_id != user_id:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if sub_before.provider_subscription_id:
        try:
            cancel_provider_subscription(sub_before.provider_subscription_id)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Failed to cancel Stripe subscription: %s", exc)
            raise HTTPException(status_code=502, detail="Failed to cancel subscription with provider") from exc

    sub = crud.cancel_subscription(session, subscription_id, user_id=user_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    tier = crud.get_tier(session, sub.tier_id)
    to_email = f"user+{user_id}@example.com"
    subject, body = build_cancellation_email(
        to_email=to_email,
        subscription_id=sub.id,
        tier_name=tier.name if tier else "Unknown",
        period=sub.period.value,
    )
    enqueue_email(to_email=to_email, subject=subject, body=body)

    enqueue_analytics_event(
        "subscription_cancelled",
        user_id=user_id,
        subscription_id=sub.id,
        tier_id=sub.tier_id,
        period=sub.period.value,
    )

    logger.info("subscription_cancelled user_id=%s sub_id=%s", user_id, sub.id)
    return _serialize_subscription(sub)

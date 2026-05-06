from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import (
    Tier,
    User,
    Subscription,
    Payment,
    EmailLog,
    WebhookEvent,
    Period,
    SubscriptionStatus,
)


def list_tiers(session: Session) -> list[Tier]:
    return session.execute(select(Tier).order_by(Tier.id)).scalars().all()


def get_tier(session: Session, tier_id: int) -> Tier | None:
    return session.get(Tier, tier_id)


def ensure_user(session: Session, user_id: int, email: str | None = None) -> User:
    user = session.get(User, user_id)
    if not user:
        user = User(id=user_id, name=f"User {user_id}", email=email or f"user+{user_id}@example.com")
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    if email and user.email != email:
        user.email = email
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


def create_subscription(session: Session, user_id: int, tier_id: int, period: Period) -> Subscription:
    sub = Subscription(
        user_id=user_id,
        tier_id=tier_id,
        period=period,
        status=SubscriptionStatus.pending,
        end_at=datetime.now(UTC) + (timedelta(days=30) if period == Period.monthly else timedelta(days=7)),
    )
    session.add(sub)
    session.commit()
    session.refresh(sub)
    return sub


def set_checkout_session(session: Session, subscription_id: int, checkout_session_id: str) -> Subscription | None:
    sub = session.get(Subscription, subscription_id)
    if not sub:
        return None
    sub.current_checkout_session_id = checkout_session_id
    session.add(sub)
    session.commit()
    session.refresh(sub)
    return sub


def get_current_subscription_for_user(session: Session, user_id: int) -> Subscription | None:
    stmt = (
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .order_by(desc(Subscription.start_at))
    )
    subs = session.execute(stmt).scalars().all()
    for sub in subs:
        if sub.status in (SubscriptionStatus.active, SubscriptionStatus.pending):
            return sub
    return subs[0] if subs else None


def change_subscription_tier(
    session: Session,
    subscription_id: int,
    new_tier_id: int,
    user_id: int,
) -> Subscription | None:
    sub = session.get(Subscription, subscription_id)
    if not sub or sub.user_id != user_id:
        return None
    sub.tier_id = new_tier_id
    session.add(sub)
    session.commit()
    session.refresh(sub)
    return sub


def cancel_subscription(session: Session, subscription_id: int, user_id: int) -> Subscription | None:
    sub = session.get(Subscription, subscription_id)
    if not sub or sub.user_id != user_id:
        return None
    sub.status = SubscriptionStatus.cancelled
    sub.auto_renew = False
    sub.cancelled_at = datetime.now(UTC)
    sub.end_at = sub.cancelled_at
    session.add(sub)
    session.commit()
    session.refresh(sub)
    return sub


def activate_subscription_by_checkout_session(session: Session, checkout_session_id: str) -> Subscription | None:
    sub = session.execute(
        select(Subscription).where(Subscription.current_checkout_session_id == checkout_session_id)
    ).scalars().first()
    if not sub:
        return None
    sub.status = SubscriptionStatus.active
    session.add(sub)
    session.commit()
    session.refresh(sub)
    return sub


def upsert_payment_for_checkout(
    session: Session,
    *,
    checkout_session_id: str,
    subscription_id: int | None,
    user_id: int | None,
    provider_payment_id: str | None,
    provider_event_id: str | None,
    amount: float,
    currency: str,
    status: str,
) -> Payment:
    payment = session.execute(
        select(Payment).where(Payment.checkout_session_id == checkout_session_id)
    ).scalars().first()
    if not payment:
        payment = Payment(checkout_session_id=checkout_session_id)

    payment.subscription_id = subscription_id
    payment.user_id = user_id
    payment.provider_payment_id = provider_payment_id
    payment.provider_event_id = provider_event_id
    payment.amount = amount
    payment.currency = currency.upper()
    payment.status = status

    session.add(payment)
    session.commit()
    session.refresh(payment)
    return payment


def log_email(session: Session, to: str, subject: str, body: str) -> EmailLog:
    log = EmailLog(to=to, subject=subject, body=body)
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


def is_webhook_event_processed(session: Session, event_id: str) -> bool:
    existing = session.execute(select(WebhookEvent).where(WebhookEvent.event_id == event_id)).scalars().first()
    return existing is not None


def mark_webhook_event_processed(session: Session, event_id: str, event_type: str) -> WebhookEvent:
    row = WebhookEvent(event_id=event_id, event_type=event_type)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row

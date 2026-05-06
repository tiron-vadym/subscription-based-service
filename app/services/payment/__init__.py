from app import models
from app.services.payment.base import PaymentProvider
from app.services.payment.providers.stripe import StripePaymentProvider


def _get_provider() -> PaymentProvider:
    return StripePaymentProvider()


def get_subscription_amount(tier: models.Tier, period: models.Period) -> float:
    return tier.monthly_price if period == models.Period.monthly else tier.weekly_price


def create_checkout_session(
    *,
    subscription_id: int,
    user_email: str,
    tier_name: str,
    period: models.Period,
    amount: float,
):
    return _get_provider().create_checkout_session(
        subscription_id=subscription_id,
        user_email=user_email,
        tier_name=tier_name,
        period=period,
        amount=amount,
    )


def construct_webhook_event(payload: bytes, signature: str):
    return _get_provider().construct_webhook_event(payload, signature)


def cancel_provider_subscription(provider_subscription_id: str):
    return _get_provider().cancel_provider_subscription(provider_subscription_id)

def change_provider_subscription_tier(
    *,
    provider_subscription_id: str,
    tier_name: str,
    period: models.Period,
    amount: float,
):
    return _get_provider().change_provider_subscription_tier(
        provider_subscription_id=provider_subscription_id,
        tier_name=tier_name,
        period=period,
        amount=amount,
    )


__all__ = [
    "construct_webhook_event",
    "cancel_provider_subscription",
    "change_provider_subscription_tier",
    "create_checkout_session",
    "get_subscription_amount",
]

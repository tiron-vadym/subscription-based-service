import logging
from typing import Any

import stripe

from app import models
from app.core.config import settings
from app.services.payment.base import PaymentProvider

logger = logging.getLogger(__name__)


def _stripe_currency() -> str:
    return settings.STRIPE_CURRENCY.strip().lower()


def _lookup_key(*, tier_name: str, period: models.Period) -> str:
    # Keep it stable and short enough for Stripe.
    return f"{tier_name.strip().lower()}_{period.value}"


def _interval(period: models.Period) -> str:
    return "month" if period == models.Period.monthly else "week"


def _ensure_price(*, tier_name: str, period: models.Period, amount: float) -> str:
    lookup_key = _lookup_key(tier_name=tier_name, period=period)
    currency = _stripe_currency()
    unit_amount = _to_cents(amount)
    interval = _interval(period)

    prices = stripe.Price.list(lookup_keys=[lookup_key], active=True, limit=1)
    if prices.data:
        return prices.data[0].id

    product = stripe.Product.create(
        name=f"{tier_name} ({period.value})",
        description="Subscription plan",
    )
    price = stripe.Price.create(
        currency=currency,
        unit_amount=unit_amount,
        recurring={"interval": interval},
        product=product.id,
        lookup_key=lookup_key,
    )
    return price.id


class StripePaymentProvider(PaymentProvider):
    def create_checkout_session(
        self,
        *,
        subscription_id: int,
        user_email: str,
        tier_name: str,
        period: models.Period,
        amount: float,
    ) -> Any:
        if not settings.STRIPE_SECRET_KEY:
            raise RuntimeError("STRIPE_SECRET_KEY is not configured")

        stripe.api_key = settings.STRIPE_SECRET_KEY
        price_id = _ensure_price(tier_name=tier_name, period=period, amount=amount)

        session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=user_email,
            success_url=f"{settings.FRONTEND_SUCCESS_URL}?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=settings.FRONTEND_CANCEL_URL,
            line_items=[
                {
                    "price": price_id,
                    "quantity": 1,
                }
            ],
            metadata={
                "subscription_id": str(subscription_id),
                "period": period.value,
            },
        )

        logger.info(
            "Stripe checkout created: subscription_id=%s checkout_session=%s",
            subscription_id,
            session.id,
        )
        return session

    def construct_webhook_event(self, payload: bytes, signature: str) -> Any:
        if not settings.STRIPE_WEBHOOK_SECRET:
            raise RuntimeError("STRIPE_WEBHOOK_SECRET is not configured")

        return stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=settings.STRIPE_WEBHOOK_SECRET,
        )

    def cancel_provider_subscription(self, provider_subscription_id: str) -> Any:
        if not settings.STRIPE_SECRET_KEY:
            raise RuntimeError("STRIPE_SECRET_KEY is not configured")
        stripe.api_key = settings.STRIPE_SECRET_KEY
        return stripe.Subscription.delete(provider_subscription_id)

    def change_provider_subscription_tier(
        self,
        *,
        provider_subscription_id: str,
        tier_name: str,
        period: models.Period,
        amount: float,
    ) -> Any:
        if not settings.STRIPE_SECRET_KEY:
            raise RuntimeError("STRIPE_SECRET_KEY is not configured")
        stripe.api_key = settings.STRIPE_SECRET_KEY

        price_id = _ensure_price(tier_name=tier_name, period=period, amount=amount)
        sub = stripe.Subscription.retrieve(provider_subscription_id, expand=["items.data.price"])
        if not sub.get("items", {}).get("data"):
            raise RuntimeError("Stripe subscription has no items")

        item_id = sub["items"]["data"][0]["id"]
        return stripe.Subscription.modify(
            provider_subscription_id,
            items=[{"id": item_id, "price": price_id}],
            proration_behavior="none",
        )


def _to_cents(amount: float) -> int:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    return int(round(amount * 100))

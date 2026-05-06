from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import Period, SubscriptionStatus


class BaseModelORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TierRead(BaseModelORM):
    id: int
    name: str
    monthly_price: float
    weekly_price: float
    description: str | None


class SubscriptionCreate(BaseModel):
    tier_id: int
    period: Period


class SubscriptionRead(BaseModelORM):
    id: int
    user_id: int
    tier_id: int
    period: Period
    status: SubscriptionStatus
    start_at: datetime
    end_at: datetime | None


class SubscriptionChangeTier(BaseModel):
    new_tier_id: int


class CheckoutSessionResponse(BaseModel):
    subscription_id: int
    checkout_session_id: str
    checkout_url: str


class PaymentRead(BaseModelORM):
    id: int
    subscription_id: int | None
    provider_payment_id: str | None
    amount: float
    currency: str
    status: str
    created_at: datetime

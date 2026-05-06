from abc import ABC, abstractmethod
from typing import Any

from app import models


class PaymentProvider(ABC):
    @abstractmethod
    def create_checkout_session(
        self,
        *,
        subscription_id: int,
        user_email: str,
        tier_name: str,
        period: models.Period,
        amount: float,
    ) -> Any:
        ...

    @abstractmethod
    def construct_webhook_event(self, payload: bytes, signature: str) -> Any:
        ...

    @abstractmethod
    def cancel_provider_subscription(self, provider_subscription_id: str) -> Any:
        ...

    @abstractmethod
    def change_provider_subscription_tier(
        self,
        *,
        provider_subscription_id: str,
        tier_name: str,
        period: models.Period,
        amount: float,
    ) -> Any:
        ...

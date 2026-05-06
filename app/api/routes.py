from fastapi import APIRouter

from app.api.v1 import subscriptions, tiers, webhooks

api_router = APIRouter()

api_router.include_router(tiers.router, prefix="/tiers", tags=["tiers"])
api_router.include_router(subscriptions.router, prefix="/subscriptions", tags=["subscriptions"])
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])

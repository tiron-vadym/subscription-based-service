from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import crud
from app.api.deps import get_demo_user_id
from app.db import get_session

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@router.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    user_id: int = Depends(get_demo_user_id),
    session: Session = Depends(get_session),
):
    tiers = sorted(crud.list_tiers(session), key=lambda tier: tier.id)
    current = crud.get_current_subscription_for_user(session, user_id)
    current_tier = crud.get_tier(session, current.tier_id) if current else None

    tiers_payload = [
        {
            "id": tier.id,
            "name": tier.name,
            "monthly_price": tier.monthly_price,
            "weekly_price": tier.weekly_price,
            "description": tier.description or "",
        }
        for tier in tiers
    ]

    bootstrap_state = {
        "user_id": user_id,
        "tiers": tiers_payload,
        "current_subscription": {
            "id": current.id if current else None,
            "tier_id": current.tier_id if current else None,
            "status": current.status.value if current else None,
            "period": current.period.value if current else None,
            "provider_subscription_id": current.provider_subscription_id if current else None,
        },
    }

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user_id": user_id,
            "tiers": tiers_payload,
            "current_subscription": current,
            "current_tier": current_tier,
            "bootstrap_state": bootstrap_state,
        },
    )
